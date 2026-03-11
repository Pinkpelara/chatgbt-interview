FROM python:3.10-slim
WORKDIR /app
COPY public ./public
EXPOSE 3000
CMD ["python","-m","http.server","3000","-d","public"]
