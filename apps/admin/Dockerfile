FROM node:22-alpine

WORKDIR /app

# Install dependencies from the lockfile so local and CI installs match.
COPY package.json package-lock.json ./
RUN npm ci

COPY . .

EXPOSE 5173

CMD ["npm", "run", "dev", "--", "--host", "0.0.0.0", "--port", "5173"]
