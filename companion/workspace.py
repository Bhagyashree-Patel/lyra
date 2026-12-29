"""Native macOS window for the local research workspace."""
import queue
import threading

import AppKit as ui
import objc
from Foundation import NSObject, NSTimer, NSURL, NSURLRequest, NSUserDefaults
from WebKit import WKWebView, WKWebViewConfiguration

HOME = "http://127.0.0.1:3000/dashboard"
DOCKER = "Docker default"


def install_menu(app):
    bar = ui.NSMenu.new()
    for title, actions in [
        ("Lyra", [("Quit Lyra", "terminate:", "q")]),
        ("Edit", [("Undo", "undo:", "z"), ("Redo", "redo:", "Z"),
                  ("Cut", "cut:", "x"), ("Copy", "copy:", "c"),
                  ("Paste", "paste:", "v"), ("Select All", "selectAll:", "a")]),
        ("Window", [("Minimize", "performMiniaturize:", "m"), ("Close", "performClose:", "w")]),
    ]:
        item = bar.addItemWithTitle_action_keyEquivalent_(title, None, "")
        menu = ui.NSMenu.alloc().initWithTitle_(title)
        for label, action, shortcut in actions:
            menu.addItemWithTitle_action_keyEquivalent_(label, action, shortcut)
        item.setSubmenu_(menu)
    app.setMainMenu_(bar)


class Workspace(NSObject, protocols=[objc.protocolNamed("WKNavigationDelegate"), objc.protocolNamed("WKUIDelegate")]):
    @objc.python_method
    def start(self, models, run):
        self.models = models
        self.run_model = run
        self.events = queue.Queue()
        self.stop = threading.Event()
        self.worker = None
        self.target = DOCKER
        self.defaults = NSUserDefaults.standardUserDefaults()
        self.refreshing = False
        self.window = ui.NSWindow.alloc().initWithContentRect_styleMask_backing_defer_(
            ((0, 0), (960, 740)),
            ui.NSWindowStyleMaskTitled | ui.NSWindowStyleMaskClosable |
            ui.NSWindowStyleMaskMiniaturizable | ui.NSWindowStyleMaskResizable,
            ui.NSBackingStoreBuffered, False)
        self.window.setTitle_("Lyra")
        self.window.setReleasedWhenClosed_(False)
        self.window.setContentMinSize_((640, 440))
        self.window.center()
        view = self.window.contentView()
        self.browser = WKWebView.alloc().initWithFrame_configuration_(
            ((0, 48), (960, 692)), WKWebViewConfiguration.new())
        self.browser.setAutoresizingMask_(ui.NSViewWidthSizable | ui.NSViewHeightSizable)
        self.browser.setNavigationDelegate_(self)
        self.browser.setUIDelegate_(self)
        self.browser.setAllowsBackForwardNavigationGestures_(True)
        view.addSubview_(self.browser)

        label = ui.NSTextField.labelWithString_("Model")
        label.setFrame_(((16, 15), (48, 18)))
        view.addSubview_(label)
        self.picker = ui.NSPopUpButton.alloc().initWithFrame_pullsDown_(((65, 10), (210, 28)), False)
        self.picker.addItemWithTitle_(DOCKER)
        self.picker.setTarget_(self)
        self.picker.setAction_("choose:")
        view.addSubview_(self.picker)
        refresh = ui.NSButton.buttonWithTitle_target_action_("Refresh", self, "refresh:")
        refresh.setFrame_(((280, 10), (80, 28)))
        view.addSubview_(refresh)
        self.status = ui.NSTextField.labelWithString_("Opening workspace…")
        self.status.setFrame_(((370, 14), (570, 20)))
        self.status.setAutoresizingMask_(ui.NSViewWidthSizable)
        self.status.setTextColor_(ui.NSColor.secondaryLabelColor())
        self.status.setLineBreakMode_(ui.NSLineBreakByTruncatingTail)
        view.addSubview_(self.status)
        self.window.makeKeyAndOrderFront_(None)
        self.load()
        self.refresh_(None)
        self.timer = NSTimer.scheduledTimerWithTimeInterval_target_selector_userInfo_repeats_(
            0.25, self, "tick:", None, True)

    @objc.python_method
    def load(self):
        self.offline = False
        self.browser.loadRequest_(NSURLRequest.requestWithURL_(NSURL.URLWithString_(HOME)))

    def webView_createWebViewWithConfiguration_forNavigationAction_windowFeatures_(self, web, config, action, features):
        url = action.request().URL()
        if url and url.scheme() in ("http", "https"):
            ui.NSWorkspace.sharedWorkspace().openURL_(url)
        return None

    def webView_didFailProvisionalNavigation_withError_(self, web, navigation, error):
        if error.code() == -999:
            return
        self.offline = True
        web.loadHTMLString_baseURL_("""<style>body{background:#fafbf7;color:#163e34;
        margin:15%;font:17px/1.6 system-ui}h1{font:38px Georgia}a{color:#12654c}</style>
        <h1>Start Lyra on this Mac</h1><p>Open Docker Desktop and run
        <code>docker compose up</code> in your Lyra folder. Once the web service
        starts, click Refresh below.</p>""", NSURL.URLWithString_(HOME))

    def refresh_(self, sender):
        if sender and self.offline:
            self.load()
        if self.refreshing:
            return
        self.refreshing = True

        def fetch():
            try:
                names = self.models()
            except (OSError, ValueError, KeyError):
                names = []
            self.events.put(("models", names))

        threading.Thread(target=fetch, daemon=True).start()

    def choose_(self, sender):
        self.target = str(self.picker.titleOfSelectedItem())
        self.defaults.setObject_forKey_(self.target, "LyraModel")
        if self.worker and self.worker.is_alive():
            self.stop.set()
            self.status.setStringValue_("Switching models…")
        else:
            self.start_worker()

    @objc.python_method
    def start_worker(self):
        self.worker = None
        if self.target == DOCKER:
            self.status.setStringValue_("Using the local workspace")
            return
        self.stop = threading.Event()
        self.status.setStringValue_("Connecting to Ollama…")
        self.worker = threading.Thread(target=self.run_model,
                                       args=(self.target, self.stop, self.events), daemon=True)
        self.worker.start()

    def tick_(self, timer):
        while not self.events.empty():
            item = self.events.get()
            if isinstance(item, tuple):
                self.refreshing = False
                names = item[1]
                selected = self.defaults.stringForKey_("LyraModel") or DOCKER
                self.picker.removeAllItems()
                self.picker.addItemsWithTitles_([DOCKER, *names])
                if selected in names:
                    self.picker.selectItemWithTitle_(selected)
                if self.target != self.picker.titleOfSelectedItem():
                    self.choose_(None)
                elif self.target == DOCKER:
                    self.status.setStringValue_("Using Docker" if names else "Using Docker · Start Ollama to add Mac models")
            elif not self.stop.is_set():
                self.status.setStringValue_(item)
        if self.worker and self.stop.is_set() and not self.worker.is_alive():
            self.start_worker()

    def applicationShouldTerminateAfterLastWindowClosed_(self, app):
        return True

    def applicationWillTerminate_(self, notification):
        self.timer.invalidate()
        self.stop.set()
        if self.worker:
            self.worker.join(timeout=2)


def open_workspace(models, run):
    app = ui.NSApplication.sharedApplication()
    app.setActivationPolicy_(ui.NSApplicationActivationPolicyRegular)
    install_menu(app)
    delegate = Workspace.new()
    app.setDelegate_(delegate)
    delegate.start(models, run)
    app.activateIgnoringOtherApps_(True)
    app.run()
