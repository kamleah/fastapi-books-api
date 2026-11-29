# DEVELOPMENT frontend image: runs `next dev` with hot reload.
# Production image: frontend/Dockerfile.prod
FROM node:24-alpine

WORKDIR /app

ENV NODE_ENV=development
ENV NEXT_TELEMETRY_DISABLED=1

COPY package.json ./
RUN npm install

COPY . .

EXPOSE 3000

CMD ["npm", "run", "dev"]
