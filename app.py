from flask import Flask,request
from website.simple_auth import simple_auth
from website.routes.projects import projects_bp
from website.routes.tasks import tasks_bp
from website.logger import logger
import logging

app = Flask(__name__)
app.register_blueprint(simple_auth, url_prefix='/auth')
app.register_blueprint(projects_bp, url_prefix='/api')
app.register_blueprint(tasks_bp, url_prefix='/api')
@app.route('/')
def hello_world():
    return 'Hello World!'

@app.before_request
def log_request_info():
    try:
        logger.info(
            f"Request: {request.method} {request.path} | "
            f"Headers: {dict(request.headers)} | "
            f"Body: {request.get_json(silent=True)}"
        )
    except Exception as e:
        logger.error(f"Failed to log request: {str(e)}")


@app.after_request
def log_response_info(response):
    try:
        logger.info(
            f"Response: Status={response.status} | Data={response.get_data(as_text=True)}"
        )
        logging.getLogger('werkzeug').disabled = False

    except Exception as e:
        logger.error(f"Failed to log response: {str(e)}")
    return response





if __name__ == '__main__':
    app.run(debug=True)
