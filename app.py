import os
import secrets
from flask import Flask, render_template
from models.database import init_db
from routes.api import api_bp

def create_app():
    app = Flask(__name__)
    app.config['SECRET_KEY'] = secrets.token_hex(16)
    app.config['MAX_CONTENT_LENGTH'] = 32 * 1024 * 1024  # 32 MB max
    
    # Initialize DB & Samples
    init_db()
    from utils.sample_generator import generate_samples
    generate_samples()
    
    # Register blueprints
    app.register_blueprint(api_bp, url_prefix='/api')
    
    @app.route('/')
    def index():
        return render_template('index.html')
        
    return app

if __name__ == '__main__':
    app = create_app()
    app.run(debug=True, port=5000)
