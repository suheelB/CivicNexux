"""Complaint intake: geofence, photos, de-duplication and retrieval.

The modules are deliberately small:

- :mod:`app.complaints.errors` - bilingual problems the API turns into JSON.
- :mod:`app.complaints.photos` - validate, compress and EXIF-strip uploads.
- :mod:`app.complaints.storage` - put objects in MinIO/S3 and sign URLs.
- :mod:`app.complaints.queue` - hand a new complaint to the AI worker.
- :mod:`app.complaints.dedup` - find a recent, nearby, same-category report.
- :mod:`app.complaints.service` - the intake transaction and read queries.
"""
