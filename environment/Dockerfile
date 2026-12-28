FROM python:3.11-slim
WORKDIR /workspace
COPY environment/requirements.txt /workspace/environment/requirements.txt
RUN python -m pip install --no-cache-dir -r /workspace/environment/requirements.txt
COPY src /workspace/src
COPY tests /workspace/tests
COPY instruction.md task.yaml rubric.json /workspace/
ENV PYTHONPATH=/workspace/src
ENV PYTHONDONTWRITEBYTECODE=1
CMD ["pytest", "-q", "tests"]
