FROM python:3.11-slim-bookworm@sha256:528257d48c1da0dcecc2e725d1ae34498d60c965f1241e39cd6a85a8859bdf84
COPY requirements.txt /opt/requirements.txt
RUN python -m pip install --disable-pip-version-check --no-cache-dir --only-binary=:all: -r /opt/requirements.txt
ENV OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1
COPY worker.py /opt/worker.py
WORKDIR /tmp
USER 65534:65534
ENTRYPOINT ["python", "-IBu", "/opt/worker.py"]
