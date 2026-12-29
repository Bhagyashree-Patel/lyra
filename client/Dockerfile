FROM node:24-bookworm-slim AS build
WORKDIR /app
RUN npm install -g pnpm@10.30.3
COPY package.json pnpm-lock.yaml pnpm-workspace.yaml ./
RUN pnpm install --frozen-lockfile
COPY . .
ENV NEXT_PUBLIC_LYRA_LOCAL=1 NEXT_TELEMETRY_DISABLED=1
RUN pnpm build
# Preserve the full SWC helper package, including ESM files missed by tracing.
RUN for dir in node_modules/.pnpm/@swc+helpers@*/node_modules/@swc/helpers; do \
      mkdir -p ".next/standalone/$dir" && cp -R "$dir/." ".next/standalone/$dir/"; \
    done

FROM node:24-bookworm-slim
WORKDIR /app
ENV HOSTNAME=0.0.0.0 PORT=3000 NEXT_TELEMETRY_DISABLED=1
COPY --from=build /app/.next/standalone ./
COPY --from=build /app/.next/static ./.next/static
COPY --from=build /app/public ./public
USER node
CMD ["node", "server.js"]
