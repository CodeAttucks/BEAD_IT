FROM node:22-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ENV PILOT_API_ORIGIN=http://api:8000
RUN npm run build
USER node
CMD ["npm","exec","next","start","--","-H","0.0.0.0"]
