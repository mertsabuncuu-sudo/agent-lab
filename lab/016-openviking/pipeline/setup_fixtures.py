"""One-time: import the existing glossary pages into OpenViking."""
from openviking_sdk import SyncHTTPClient
c = SyncHTTPClient(url="http://127.0.0.1:1934"); c.initialize()
print(c.add_resource(path="fixtures/existing.md", to="viking://resources/glossary/existing.md", wait=True))
