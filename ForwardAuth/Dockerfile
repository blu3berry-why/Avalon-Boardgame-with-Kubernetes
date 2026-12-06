FROM python:3.10-slim

WORKDIR /python-docker

COPY requirements.txt requirements.txt
RUN pip3 install -r requirements.txt

COPY . .

EXPOSE 5000

# gunicorn instead of Flask's development server; settings in gunicorn.conf.py.
CMD [ "gunicorn", "--config", "gunicorn.conf.py", "app:app" ]
