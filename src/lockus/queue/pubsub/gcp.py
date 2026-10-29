"""Adaptador sincrono, construido solo cuando se selecciona gcp."""

from google.cloud import pubsub_v1  # type: ignore[import-untyped]


class GcpPublisher:
    def __init__(self, project_id: str) -> None:
        if not project_id:
            raise ValueError("GCP_PROJECT_ID is required")
        self._project_id = project_id
        self._client = pubsub_v1.PublisherClient()

    def publish(self, topic: str, data: bytes, attributes: dict[str, str]) -> str:
        path = (
            topic
            if topic.startswith("projects/")
            else self._client.topic_path(self._project_id, topic)
        )
        return str(self._client.publish(path, data, **attributes).result(timeout=30))
