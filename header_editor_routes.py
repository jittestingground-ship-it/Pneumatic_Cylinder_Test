import os
import json
from flask import Blueprint, render_template, request, jsonify, current_app, send_from_directory, redirect, url_for
from werkzeug.utils import secure_filename

header_editor_bp = Blueprint('header_editor', __name__, template_folder='templates')

CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'header_editor', 'promo_config.json')
UPLOAD_FOLDER = os.path.join(os.path.dirname(__file__), 'header_editor', 'static', 'images')

# --- JSON helpers ---
def read_config():
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)

def write_config(data):
    with open(CONFIG_PATH, 'w') as f:
        json.dump(data, f, indent=2)

@header_editor_bp.route('/header_promotions_updater')
def editor():
    config = read_config()
    return render_template('header_editor/header_promotions_updater.html', config=config)

@header_editor_bp.route('/header_editor/get_config')
def get_config():
    return jsonify(read_config())

@header_editor_bp.route('/header_editor/set_config', methods=['POST'])
def set_config():
    data = request.json
    write_config(data)
    return jsonify({'status': 'ok'})

@header_editor_bp.route('/header_editor/upload_promo', methods=['POST'])
def upload_promo():
    if 'promo_image' not in request.files:
        return jsonify({'error': 'No file'}), 400
    file = request.files['promo_image']
    # Save to static/promos/current_promo.png
    static_dir = os.path.join(os.path.dirname(__file__), 'static')
    promos_dir = os.path.join(static_dir, '..', 'static', 'promos')
    promos_dir = os.path.abspath(promos_dir)
    os.makedirs(promos_dir, exist_ok=True)
    # Set permissions (rwxr-xr-x for dir, rw-r--r-- for file)
    os.chmod(promos_dir, 0o755)
    save_path = os.path.join(promos_dir, 'current_promo.png')
    file.save(save_path)
    os.chmod(save_path, 0o644)
    # Update config
    config = read_config()
    config['promo_image'] = '/static/promos/current_promo.png'
    write_config(config)
    # If AJAX/fetch, return JSON. If normal form POST, redirect.
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest' or request.accept_mimetypes['application/json'] > request.accept_mimetypes['text/html']:
        return jsonify({'status': 'ok', 'image_url': '/static/promos/current_promo.png'})
    else:
        return redirect(url_for('header_editor.editor'))

@header_editor_bp.route('/header_editor/email_header')
def email_header():
    config = read_config()
    return render_template('header_editor/email_header.html', config=config)

# Move set_promo_link route here, after Blueprint definition
@header_editor_bp.route('/header_editor/set_promo_link', methods=['POST'])
def set_promo_link():
    data = request.get_json()
    new_link = data.get('promo_link', '').strip()
    if not new_link:
        return jsonify({'error': 'No link provided'}), 400
    # Add protocol if missing
    if not (new_link.startswith('http://') or new_link.startswith('https://')):
        new_link = 'https://' + new_link
    config = read_config()
    config['promo_link'] = new_link
    write_config(config)
    return jsonify({'status': 'ok', 'promo_link': new_link})
