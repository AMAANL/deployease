FROM node:22-alpine
WORKDIR /app
COPY package.json ./
RUN npm install --omit=dev
COPY server.js ./
RUN adduser -D -u 10001 appuser
USER appuser
ENV PORT=3000
EXPOSE 3000
CMD ["npm", "start"]
