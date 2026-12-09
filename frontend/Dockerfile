# frontend/Dockerfile
# Imagen ligera de Node.js (24 LTS: incluye corepack, que activa pnpm)
FROM node:24-alpine

# Activa pnpm en la versión fijada en package.json ("packageManager")
RUN corepack enable

WORKDIR /app

# Dependencias primero (capa cacheable): manifiesto, ajustes y lockfile de pnpm
COPY package.json pnpm-workspace.yaml pnpm-lock.yaml ./
RUN pnpm install --frozen-lockfile

# Resto del código
COPY . .

# Puerto por defecto de Vite
EXPOSE 5173

# Modo desarrollo, expuesto en la red de Docker
CMD ["pnpm", "dev", "--host"]