FROM python:3.13-slim

COPY udp_web_server.py /app/udp_web_server.py

WORKDIR /data
RUN chown nobody:nogroup /data
USER nobody:nogroup

EXPOSE 7777/udp 8080/tcp

ENTRYPOINT ["python", "-u", "/app/udp_web_server.py"]
