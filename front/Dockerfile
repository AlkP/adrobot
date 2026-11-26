FROM node:22-alpine

WORKDIR /app

COPY package*.json ./
RUN npm install

COPY . .

# Флаг --host обязателен, чтобы Vite был доступен из браузера за пределами Docker
CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0"]
