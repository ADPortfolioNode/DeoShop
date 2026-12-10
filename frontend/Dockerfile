FROM node:20-slim
WORKDIR /app
COPY frontend/package.json frontend/package-lock.json* ./
RUN npm install
COPY frontend ./
RUN npm run build
EXPOSE 3009
CMD ["./node_modules/.bin/vite", "preview", "--host", "0.0.0.0", "--port", "3009"]
