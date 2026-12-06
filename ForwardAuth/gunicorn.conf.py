# gunicorn settings for the ForwardAuth image (see Dockerfile).
import os
import sys

bind = "0.0.0.0:5000"
# Two sync workers suit the Raspberry Pi 4 (4 cores shared with the rest of the stack).
workers = 2
worker_class = "sync"
accesslog = "-"


def on_starting(server):
    # app.py exits when JWT_SECRET is missing, but it does so inside a worker, and the
    # gunicorn master would respawn that worker forever instead of stopping. Checking
    # here, in the master, makes the container exit so Kubernetes shows the failure.
    if not os.getenv("JWT_SECRET"):
        sys.exit("JWT_SECRET is not set: refusing to start without a token signing key.")
