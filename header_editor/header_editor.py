import os
import json
from flask import Flask, render_template, request, jsonify, send_from_directory
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['UPLOAD_FOLDER'] = os.path.join(os.path.dirname(__file__), 'static', 'images')
CONFIG_PATH = os.path.join(os.path.dirname(__file__), 'promo_config.json')

# --- JSON helpers ---
def read_config():
    with open(CONFIG_PATH, 'r') as f:
        return json.load(f)

def write_config(data):
    with open(CONFIG_PATH, 'w') as f:
        json.dump(data, f, indent=2)

@app.route('/')
def editor():
    config = read_config()
    return render_template('header_promotions_updater.html', config=config)

@app.route('/get_config')
def get_config():
    return jsonify(read_config())

@app.route('/set_config', methods=['POST'])
def set_config():
    data = request.json
    write_config(data)
    return jsonify({'status': 'ok'})

@app.route('/upload_promo', methods=['POST'])
def upload_promo():
    if 'promo_image' not in request.files:
        return jsonify({'error': 'No file'}), 400
    file = request.files['promo_image']
    filename = secure_filename('promo.png')
    path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
    file.save(path)
    config = read_config()
    config['promo_image'] = f'static/images/{filename}'
    write_config(config)
    return jsonify({'status': 'ok', 'path': config['promo_image']})

@app.route('/email_header')
def email_header():
    config = read_config()
    return render_template('email_header.html', config=config)

if __name__ == '__main__':
    app.run(debug=True)
