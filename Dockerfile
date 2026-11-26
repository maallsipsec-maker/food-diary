FROM python:3.12-slim
WORKDIR /app
COPY server.py ./
COPY static ./static
RUN useradd -r -u 10001 app && mkdir /data && chown app /data
USER app
ENV DB_PATH=/data/naplo.db PORT=8080
EXPOSE 8080
HEALTHCHECK --interval=30s --timeout=3s CMD python -c "import urllib.request,os;urllib.request.urlopen('http://127.0.0.1:'+os.environ['PORT']+'/healthz',timeout=2)"
CMD ["python","-u","server.py"]
