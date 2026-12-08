FROM apache/airflow:2.9.0-python3.11

USER root
RUN apt-get update \
    && (apt-get install -y libaio1 || apt-get install -y libaio1t64) \
    && rm -rf /var/lib/apt/lists/*

USER airflow
COPY requirements.txt /requirements.txt
RUN pip install --no-cache-dir -r /requirements.txt

ENV PYTHONPATH=/opt/airflow

COPY --chown=airflow:root src /opt/airflow/src
COPY --chown=airflow:root scripts /opt/airflow/scripts
COPY --chown=airflow:root sql /opt/airflow/sql
COPY --chown=airflow:root data /opt/airflow/data
