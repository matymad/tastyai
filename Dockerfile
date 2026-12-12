FROM nikolaik/python-nodejs:latest
WORKDIR /home/pn/app

COPY --from=docker.io/astral/uv:latest /uv /uvx /bin/
RUN npm install -g @fission-ai/openspec@latest