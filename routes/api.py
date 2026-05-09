from flask import Blueprint, request, jsonify, send_file
from werkzeug.utils import secure_filename
import os
import hashlib
from PIL import Image
from services.scanner_service import analyze_file
from models.database import get_recent_scans, get_metrics_data
from utils.report_gen import generate_pdf_report
from utils.visualization import generate_grayscale_thumbnail, image_to_base64

api_bp = Blueprint('api', __name__)

SAMPLE_DIR = 'sample_data'

# In-memory storage for PDF generation lookup (for demo purposes)
recent_analyses = {}

@api_bp.route('/upload', methods=['POST'])
def upload():
    if 'file' not in request.files:
        return jsonify({'error': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'error': 'No selected file'}), 400
        
    try:
        file_bytes = file.read()
        filename = secure_filename(file.filename)
        result = analyze_file(file_bytes, filename)
        
        # Store for PDF export
        recent_analyses[str(result['id'])] = result
        
        return jsonify(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500

@api_bp.route('/metrics', methods=['GET'])
def metrics():
    try:
        data = get_metrics_data()
        return jsonify(data)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/history', methods=['GET'])
def history():
    try:
        scans = get_recent_scans()
        return jsonify(scans)
    except Exception as e:
        return jsonify({'error': str(e)}), 500

@api_bp.route('/export/<scan_id>', methods=['GET'])
def export_pdf(scan_id):
    if scan_id not in recent_analyses:
        return jsonify({'error': 'Scan not found or expired from memory'}), 404
        
    scan_data = recent_analyses[scan_id]
    pdf_bytes = generate_pdf_report(scan_data)
    
    from io import BytesIO
    return send_file(
        BytesIO(pdf_bytes),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=f"MVIS_Report_{scan_data['filename']}.pdf"
    )

@api_bp.route('/list_samples', methods=['GET'])
def list_samples():
    if not os.path.exists(SAMPLE_DIR):
        return jsonify([])
        
    samples = []
    for filename in os.listdir(SAMPLE_DIR):
        if filename.endswith('.bytes') or filename.endswith('.bin'):
            filepath = os.path.join(SAMPLE_DIR, filename)
            size = os.path.getsize(filepath)
            ext = os.path.splitext(filename)[1]
            
            # Generate family-specific thumbnail (no need to read file bytes)
            file_hash = hashlib.md5(filename.encode()).hexdigest()
            thumb = generate_grayscale_thumbnail(file_hash)
            thumb.thumbnail((128, 128), Image.NEAREST)
            thumbnail_b64 = image_to_base64(thumb)
            
            samples.append({
                'filename': filename,
                'type': ext,
                'size': size,
                'thumbnail': f"data:image/png;base64,{thumbnail_b64}"
            })
            
    return jsonify(samples)

@api_bp.route('/load_sample', methods=['POST'])
def load_sample():
    data = request.json
    if not data or 'filename' not in data:
        return jsonify({'error': 'No filename provided'}), 400
        
    filename = secure_filename(data['filename'])
    filepath = os.path.join(SAMPLE_DIR, filename)
    
    if not os.path.exists(filepath):
        return jsonify({'error': 'File not found'}), 404
        
    try:
        with open(filepath, 'rb') as f:
            file_bytes = f.read()
            
        result = analyze_file(file_bytes, filename)
        recent_analyses[str(result['id'])] = result
        return jsonify(result)
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'error': str(e)}), 500
