FROM node:22-bookworm-slim
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG NEXT_PUBLIC_PILOT_ORIGIN=http://localhost:3000
ENV NEXT_PUBLIC_PILOT_ORIGIN=$NEXT_PUBLIC_PILOT_ORIGIN
ENV PILOT_API_ORIGIN=http://api:8000
RUN npm run build
USER node
CMD ["npm","exec","next","start","--","-H","0.0.0.0"]
