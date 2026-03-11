FROM python:3.10-slim
WORKDIR /app
RUN pip install flask==3.0.3
COPY main.py .
EXPOSE 8300
CMD ["python","main.py"]
