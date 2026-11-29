from google.cloud import storage
import os
import logging


class StorageClient:
    def __init__(self):
        # GCP_PROJECT_ID is optional: without it the client uses the project
        # from Application Default Credentials (e.g. the Cloud Run service's).
        self.client = storage.Client(project=os.environ.get('GCP_PROJECT_ID') or None)
        self.bucket_name = os.environ.get('GCS_BUCKET_NAME')
        if not self.bucket_name:
            raise ValueError("GCS_BUCKET_NAME environment variable is not set")
        logging.info(f"Initializing StorageClient with bucket: {self.bucket_name}")
        self.bucket = self.client.bucket(self.bucket_name)

    def upload_from_memory(self, buffer, destination_blob_name):
        """Uploads a file from memory to Cloud Storage."""
        logging.info(f"Attempting to upload to {destination_blob_name}")
        blob = self.bucket.blob(destination_blob_name)

        try:
            buffer.seek(0)
            blob.upload_from_file(
                buffer, 
                content_type='image/png',
                predefined_acl='publicRead'
            )
            
            # Construct the direct GCS URL
            public_url = f"https://storage.googleapis.com/{self.bucket_name}/{destination_blob_name}"
            logging.info(f"Successfully uploaded to {public_url}")
            return public_url
        except Exception as e:
            logging.error(f"Error uploading to GCS: {str(e)}")
            raise

    def delete_blob(self, blob_name):
        """Deletes a blob from the bucket."""
        try:
            blob = self.bucket.blob(blob_name)
            if blob.exists():
                blob.delete()
                logging.info(f"Successfully deleted {blob_name}")
            else:
                logging.warning(f"Tried to delete non-existent blob: {blob_name}")
        except Exception as e:
            logging.error(f"Error deleting from GCS: {str(e)}")
            # Re-raise the exception so we know if cleanup is failing
            raise
