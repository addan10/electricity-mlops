"""Collection-level repositories.

One file per Mongo collection. Each file owns:
  - the collection name constant
  - the typed CRUD helpers for that collection
Routes and services NEVER talk to Mongo directly; they go through here.
"""