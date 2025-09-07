"""
Flask Web Application for Business Card Analyzer
Provides web interface for uploading and analyzing business cards
"""

from flask import Flask, render_template, request, jsonify, send_file, flash, redirect, url_for
import os
import json
import pandas as pd
from datetime import datetime
from werkzeug.utils import secure_filename
import uuid
import logging
from business_card_analyzer import BusinessCardAnalyzer
import io
import zipfile

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Flask app
app = Flask(__name__)
app.secret_key = 'Naitik@525'

# Configuration
UPLOAD_FOLDER = 'uploads'
PROCESSED_FOLDER = 'processed'
OUTPUT_FOLDER = 'output'
ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'tiff', 'bmp', 'gif'}

# Create directories
for folder in [UPLOAD_FOLDER, PROCESSED_FOLDER, OUTPUT_FOLDER]:
    os.makedirs(folder, exist_ok=True)

app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

# Initialize analyzer
analyzer = BusinessCardAnalyzer()

def allowed_file(filename):
    """Check if file extension is allowed"""
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def setup_analyzer():
    """Setup analyzer and check Ollama connection"""
    try:
        return analyzer.setup_ollama()
    except Exception as e:
        logger.error(f"Failed to setup analyzer: {e}")
        return False

# Load existing data on startup
def load_existing_data():
    """Load existing processed data from CSV if available"""
    try:
        csv_path = os.path.join(OUTPUT_FOLDER, 'all_contacts.csv')
        if os.path.exists(csv_path):
            df = pd.read_csv(csv_path)
            analyzer.extracted_data = df.to_dict('records')
            logger.info(f"Loaded {len(analyzer.extracted_data)} existing contacts")
    except Exception as e:
        logger.warning(f"Could not load existing data: {e}")

# Routes
@app.route('/')
def index():
    """Home page"""
    # Get statistics
    total_contacts = len(analyzer.extracted_data)
    recent_contacts = analyzer.extracted_data[-5:] if analyzer.extracted_data else []
    
    # Get unique companies and industries
    unique_companies = 0
    unique_industries = 0
    if analyzer.extracted_data:
        df = pd.DataFrame(analyzer.extracted_data)
        unique_companies = df['company'].nunique()
        unique_industries = df['industry'].nunique()
    
    stats = {
        'total_contacts': total_contacts,
        'unique_companies': unique_companies,
        'unique_industries': unique_industries,
        'recent_contacts': recent_contacts
    }
    
    return render_template('index.html', stats=stats)

@app.route('/upload', methods=['GET', 'POST'])
def upload_file():
    """Handle file upload and processing"""
    if request.method == 'POST':
        # Check if files were uploaded
        if 'files' not in request.files:
            flash('No files selected', 'error')
            return redirect(request.url)
        
        files = request.files.getlist('files')
        
        if not files or files[0].filename == '':
            flash('No files selected', 'error')
            return redirect(request.url)
        
        processed_files = []
        failed_files = []
        
        for file in files:
            if file and allowed_file(file.filename):
                # Secure filename and add UUID to avoid conflicts
                filename = secure_filename(file.filename)
                unique_filename = f"{uuid.uuid4()}_{filename}"
                filepath = os.path.join(app.config['UPLOAD_FOLDER'], unique_filename)
                
                try:
                    file.save(filepath)
                    
                    # Process the business card
                    result = analyzer.process_business_card(filepath)
                    
                    if result:
                        processed_files.append({
                            'filename': filename,
                            'result': result
                        })
                        # Move to processed folder
                        processed_path = os.path.join(PROCESSED_FOLDER, unique_filename)
                        os.rename(filepath, processed_path)
                    else:
                        failed_files.append(filename)
                        os.remove(filepath)  # Clean up failed file
                        
                except Exception as e:
                    logger.error(f"Error processing {filename}: {e}")
                    failed_files.append(filename)
                    if os.path.exists(filepath):
                        os.remove(filepath)
            else:
                failed_files.append(file.filename)
        
        # Save updated data
        if processed_files:
            save_all_data()
        
        # Flash messages
        if processed_files:
            flash(f'Successfully processed {len(processed_files)} business card(s)', 'success')
        if failed_files:
            flash(f'Failed to process: {", ".join(failed_files)}', 'error')
        
        return render_template('upload_results.html', 
                             processed=processed_files, 
                             failed=failed_files)
    
    return render_template('upload.html')

@app.route('/contacts')
def view_contacts():
    """View all contacts with pagination and search"""
    page = request.args.get('page', 1, type=int)
    search = request.args.get('search', '', type=str)
    per_page = 10

    # Always add stable index from analyzer.extracted_data
    contacts = [
        {**c, "idx": i} 
        for i, c in enumerate(analyzer.extracted_data)
    ]

    # Apply search filter
    if search:
        filtered_contacts = []
        for contact in contacts:
            search_fields = ['name', 'company', 'job_title', 'industry', 'email']
            for field in search_fields:
                if field in contact and contact[field]:
                    value = str(contact[field])
                    if search.lower() in value.lower():
                        filtered_contacts.append(contact)
                        break
        contacts = filtered_contacts

    # Pagination
    total = len(contacts)
    start = (page - 1) * per_page
    end = start + per_page
    contacts_page = contacts[start:end]

    # Pagination info
    has_prev = page > 1
    has_next = end < total
    prev_num = page - 1 if has_prev else None
    next_num = page + 1 if has_next else None

    pagination = {
        'has_prev': has_prev,
        'has_next': has_next,
        'prev_num': prev_num,
        'next_num': next_num,
        'page': page,
        'total': total,
        'per_page': per_page
    }

    return render_template(
        'contacts.html',
        contacts=contacts_page,
        pagination=pagination,
        search=search
    )

@app.route('/contact/<int:contact_id>')
def view_contact(contact_id):
    """View individual contact details"""
    if 0 <= contact_id < len(analyzer.extracted_data):
        contact = analyzer.extracted_data[contact_id]
        return render_template('contact_detail.html', contact=contact, contact_id=contact_id)
    else:
        flash('Contact not found', 'error')
        return redirect(url_for('view_contacts'))

@app.route('/analytics')
def analytics():
    """Analytics dashboard"""
    if not analyzer.extracted_data:
        return render_template('analytics.html', data=None)
    
    df = pd.DataFrame(analyzer.extracted_data)
    
    # Industry distribution
    industry_counts = df['industry'].value_counts().head(10).to_dict()
    
    # Company distribution
    company_counts = df['company'].value_counts().head(10).to_dict()
    
    # Monthly processing trend (if processed_date is available)
    monthly_trend = {}
    if 'processed_date' in df.columns:
        df['processed_month'] = pd.to_datetime(df['processed_date']).dt.strftime('%Y-%m')
        monthly_trend = df['processed_month'].value_counts().sort_index().to_dict()
    
    # Contact completeness
    completeness = {
        'with_email': df['email'].notna().sum(),
        'with_phone': df['phone'].notna().sum(),
        'with_website': df['website'].notna().sum(),
        'with_address': df['address'].notna().sum(),
        'total': len(df)
    }
    
    analytics_data = {
        'industry_distribution': industry_counts,
        'company_distribution': company_counts,
        'monthly_trend': monthly_trend,
        'completeness': completeness,
        'total_contacts': len(df),
        'unique_companies': df['company'].nunique(),
        'unique_industries': df['industry'].nunique()
    }
    
    return render_template('analytics.html', data=analytics_data)

@app.route('/api/search')
def api_search():
    """API endpoint for searching contacts"""
    query = request.args.get('q', '')
    field = request.args.get('field', None)
    
    if not query:
        return jsonify({'error': 'No search query provided'})
    
    results = analyzer.search_contacts(query, field)
    return jsonify({'results': results, 'count': len(results)})

@app.route('/export/<format>')
def export_data(format):
    """Export data in different formats"""
    if not analyzer.extracted_data:
        flash('No data to export', 'error')
        return redirect(url_for('index'))
    
    timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
    
    if format == 'csv':
        filename = f'business_contacts_{timestamp}.csv'
        filepath = os.path.join(OUTPUT_FOLDER, filename)
        analyzer.export_to_csv(filepath)
        return send_file(filepath, as_attachment=True)
        
    elif format == 'excel':
        filename = f'business_contacts_{timestamp}.xlsx'
        filepath = os.path.join(OUTPUT_FOLDER, filename)
        analyzer.export_to_excel(filepath)
        return send_file(filepath, as_attachment=True)
        
    elif format == 'json':
        filename = f'business_contacts_{timestamp}.json'
        filepath = os.path.join(OUTPUT_FOLDER, filename)
        
        with open(filepath, 'w', encoding='utf-8') as f:
            json.dump(analyzer.extracted_data, f, indent=2, ensure_ascii=False)
        
        return send_file(filepath, as_attachment=True)
    
    else:
        flash('Invalid export format', 'error')
        return redirect(url_for('index'))

@app.route('/api/status')
def api_status():
    """API endpoint to check system status"""
    ollama_status = setup_analyzer()
    
    return jsonify({
        'ollama_connected': ollama_status,
        'total_contacts': len(analyzer.extracted_data),
        'server_time': datetime.now().isoformat()
    })

@app.route('/delete/<int:contact_id>', methods=['POST'])
def delete_contact(contact_id):
    """Delete a contact"""
    if 0 <= contact_id < len(analyzer.extracted_data):
        deleted_contact = analyzer.extracted_data.pop(contact_id)
        save_all_data()
        flash(f'Deleted contact: {deleted_contact.get("name", "Unknown")}', 'success')
    else:
        flash('Contact not found', 'error')
    
    return redirect(url_for('view_contacts'))

@app.route('/batch_upload', methods=['GET', 'POST'])
def batch_upload():
    """Handle batch upload via ZIP file"""
    if request.method == 'POST':
        if 'zip_file' not in request.files:
            flash('No ZIP file selected', 'error')
            return redirect(request.url)
        
        zip_file = request.files['zip_file']
        
        if zip_file.filename == '':
            flash('No file selected', 'error')
            return redirect(request.url)
        
        if not zip_file.filename.lower().endswith('.zip'):
            flash('Please upload a ZIP file', 'error')
            return redirect(request.url)
        
        try:
            # Save ZIP file temporarily
            zip_path = os.path.join(UPLOAD_FOLDER, f"batch_{uuid.uuid4()}.zip")
            zip_file.save(zip_path)
            
            processed_count = 0
            failed_count = 0
            
            # Extract and process images from ZIP
            with zipfile.ZipFile(zip_path, 'r') as zip_ref:
                for file_info in zip_ref.infolist():
                    if not file_info.is_dir() and allowed_file(file_info.filename):
                        # Extract file
                        extracted_data = zip_ref.read(file_info.filename)
                        
                        # Save temporarily
                        temp_filename = f"{uuid.uuid4()}_{secure_filename(file_info.filename)}"
                        temp_path = os.path.join(UPLOAD_FOLDER, temp_filename)
                        
                        with open(temp_path, 'wb') as temp_file:
                            temp_file.write(extracted_data)
                        
                        # Process the business card
                        result = analyzer.process_business_card(temp_path)
                        
                        if result:
                            processed_count += 1
                            # Move to processed folder
                            processed_path = os.path.join(PROCESSED_FOLDER, temp_filename)
                            os.rename(temp_path, processed_path)
                        else:
                            failed_count += 1
                            os.remove(temp_path)
            
            # Clean up ZIP file
            os.remove(zip_path)
            
            # Save updated data
            if processed_count > 0:
                save_all_data()
            
            flash(f'Batch processing complete: {processed_count} processed, {failed_count} failed', 'success')
            
        except Exception as e:
            logger.error(f"Error in batch processing: {e}")
            flash('Error processing batch upload', 'error')
    
    return render_template('batch_upload.html')

def save_all_data():
    """Save all extracted data to persistent storage"""
    if analyzer.extracted_data:
        # Save to CSV
        csv_path = os.path.join(OUTPUT_FOLDER, 'all_contacts.csv')
        analyzer.export_to_csv(csv_path)
        
        # Save to JSON backup
        json_path = os.path.join(OUTPUT_FOLDER, 'all_contacts_backup.json')
        with open(json_path, 'w', encoding='utf-8') as f:
            json.dump(analyzer.extracted_data, f, indent=2, ensure_ascii=False)

# Error handlers
@app.errorhandler(404)
def not_found_error(error):
    return render_template('404.html'), 404

@app.errorhandler(500)
def internal_error(error):
    return render_template('500.html'), 500

@app.errorhandler(413)
def too_large(error):
    flash('File too large. Maximum size is 16MB.', 'error')
    return redirect(url_for('upload_file'))

# Initialize app
def init_app():
    """Initialize the application"""
    logger.info("Starting Business Card Analyzer Web App")
    
    # Load existing data
    load_existing_data()
    
    # Check Ollama connection
    if not setup_analyzer():
        logger.warning("Ollama connection failed. Some features may not work.")
    else:
        logger.info("Ollama connected successfully")

if __name__ == '__main__':
    init_app()
    app.run(debug=True, host='0.0.0.0', port=5000)