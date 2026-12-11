FROM node:20-bookworm-slim AS build
WORKDIR /srv/api
COPY package*.json ./
RUN npm ci
COPY tsconfig.json .
COPY src ./src
RUN npm run build

FROM node:20-bookworm-slim
WORKDIR /srv/api
ENV NODE_ENV=production
COPY package*.json ./
RUN npm ci --omit=dev
COPY --from=build /srv/api/dist ./dist
USER node
EXPOSE 4000
CMD ["node", "dist/index.js"]
