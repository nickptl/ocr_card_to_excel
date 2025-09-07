"""
Business Card Analyzer using Llama 3 via Ollama
Extracts structured data from business cards and exports to CSV/Excel
"""

import requests
import json
import pandas as pd
import cv2
import pytesseract
from PIL import Image
import re
import os
from datetime import datetime
import logging

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class BusinessCardAnalyzer:
    def __init__(self, ollama_url="http://localhost:11434"):
        """
        Initialize the Business Card Analyzer
        
        Args:
            ollama_url (str): URL of the Ollama server
        """
        self.ollama_url = ollama_url
        self.model_name = "llama3"
        self.extracted_data = []
        
        # Ensure Tesseract is configured (adjust path as needed)
        # pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'  # Windows
        
    def setup_ollama(self):
        """Setup and pull Llama 3 model if not available"""
        try:
            # Check if model is available
            response = requests.get(f"{self.ollama_url}/api/tags")
            models = [model['name'] for model in response.json().get('models', [])]
            
            if self.model_name not in models:
                logger.info(f"Pulling {self.model_name} model...")
                pull_response = requests.post(
                    f"{self.ollama_url}/api/pull",
                    json={"name": self.model_name}
                )
                if pull_response.status_code == 200:
                    logger.info("Model pulled successfully!")
                else:
                    logger.error("Failed to pull model")
                    return False
            
            return True
        except Exception as e:
            logger.error(f"Error setting up Ollama: {e}")
            return False
    
    def extract_text_from_image(self, image_path):
        """
        Extract text from business card image using OCR
        
        Args:
            image_path (str): Path to the business card image
            
        Returns:
            str: Extracted text
        """
        try:
            # Read image
            image = cv2.imread(image_path)
            
            # Preprocessing for better OCR
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # Apply threshold to get image with only black and white
            _, threshold = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
            
            # Extract text using Tesseract
            text = pytesseract.image_to_string(threshold, config='--psm 6')
            
            logger.info(f"Extracted text from {image_path}")
            return text.strip()
            
        except Exception as e:
            logger.error(f"Error extracting text from image: {e}")
            return ""
    
    def analyze_with_llama(self, text):
        """
        Analyze extracted text using Llama 3 to structure business card data
        
        Args:
            text (str): Raw text from business card
            
        Returns:
            dict: Structured data
        """
        prompt = f"""
        Analyze the following business card text and extract structured information. 
        Return the data in JSON format with the following fields:
        - name: Person's full name
        - job_title: Job title or position
        - company: Company name
        - phone: Phone number(s)
        - email: Email address(es)
        - website: Website URL
        - address: Physical address
        - services: List of services/products offered (if mentioned)
        - industry: Industry category
        - social_media: Social media handles if any
        
        Business card text:
        {text}
        
        Please return only valid JSON format. If a field is not found, use null or empty string.
        """
        
        try:
            response = requests.post(
                f"{self.ollama_url}/api/generate",
                json={
                    "model": self.model_name,
                    "prompt": prompt,
                    "stream": False
                }
            )
            
            if response.status_code == 200:
                result = response.json()
                llama_response = result.get('response', '')
                
                # Try to extract JSON from the response
                json_match = re.search(r'\{.*\}', llama_response, re.DOTALL)
                if json_match:
                    try:
                        structured_data = json.loads(json_match.group())
                        return structured_data
                    except json.JSONDecodeError:
                        logger.warning("Failed to parse JSON from Llama response")
                        return self.fallback_extraction(text)
                else:
                    logger.warning("No JSON found in Llama response")
                    return self.fallback_extraction(text)
            else:
                logger.error("Failed to get response from Llama")
                return self.fallback_extraction(text)
                
        except Exception as e:
            logger.error(f"Error analyzing with Llama: {e}")
            return self.fallback_extraction(text)
    
    def fallback_extraction(self, text):
        """
        Fallback method for basic data extraction using regex
        
        Args:
            text (str): Raw text from business card
            
        Returns:
            dict: Basic structured data
        """
        data = {
            "name": "",
            "job_title": "",
            "company": "",
            "phone": "",
            "email": "",
            "website": "",
            "address": "",
            "services": "",
            "industry": "",
            "social_media": ""
        }
        
        lines = text.split('\n')
        
        # Extract email
        email_pattern = r'\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b'
        emails = re.findall(email_pattern, text)
        data["email"] = ", ".join(emails) if emails else ""
        
        # Extract phone numbers
        phone_pattern = r'[\+]?[1-9]?[0-9]{7,15}'
        phones = re.findall(phone_pattern, text)
        data["phone"] = ", ".join(phones) if phones else ""
        
        # Extract website
        website_pattern = r'www\.[A-Za-z0-9.-]+\.[A-Za-z]{2,}|https?://[A-Za-z0-9.-]+\.[A-Za-z]{2,}'
        websites = re.findall(website_pattern, text)
        data["website"] = ", ".join(websites) if websites else ""
        
        # Assume first line is name if no email in it
        if lines and '@' not in lines[0]:
            data["name"] = lines[0].strip()
        
        return data
    
    def process_business_card(self, image_path):
        """
        Complete pipeline to process a business card
        
        Args:
            image_path (str): Path to business card image
            
        Returns:
            dict: Structured business card data
        """
        logger.info(f"Processing business card: {image_path}")
        
        # Extract text from image
        raw_text = self.extract_text_from_image(image_path)
        
        if not raw_text:
            logger.warning("No text extracted from image")
            return None
        
        # Analyze with Llama 3
        structured_data = self.analyze_with_llama(raw_text)
        
        # Add metadata
        structured_data["source_file"] = os.path.basename(image_path)
        structured_data["processed_date"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        structured_data["raw_text"] = raw_text
        
        self.extracted_data.append(structured_data)
        logger.info("Business card processed successfully")
        
        return structured_data
    
    def process_multiple_cards(self, image_folder):
        """
        Process multiple business cards from a folder
        
        Args:
            image_folder (str): Path to folder containing business card images
        """
        supported_formats = ('.png', '.jpg', '.jpeg', '.tiff', '.bmp')
        
        for filename in os.listdir(image_folder):
            if filename.lower().endswith(supported_formats):
                image_path = os.path.join(image_folder, filename)
                self.process_business_card(image_path)
    
    def export_to_csv(self, output_path="business_cards.csv"):
        """
        Export extracted data to CSV file
        
        Args:
            output_path (str): Path for output CSV file
        """
        if not self.extracted_data:
            logger.warning("No data to export")
            return
        
        df = pd.DataFrame(self.extracted_data)
        df.to_csv(output_path, index=False, encoding='utf-8')
        logger.info(f"Data exported to {output_path}")
    
    def export_to_excel(self, output_path="business_cards.xlsx"):
        """
        Export extracted data to Excel file
        
        Args:
            output_path (str): Path for output Excel file
        """
        if not self.extracted_data:
            logger.warning("No data to export")
            return
        
        df = pd.DataFrame(self.extracted_data)
        
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Business Cards', index=False)
            
            # Add a summary sheet
            summary_df = pd.DataFrame({
                'Total Cards': [len(df)],
                'Companies': [df['company'].nunique()],
                'Industries': [df['industry'].nunique()],
                'Processing Date': [datetime.now().strftime("%Y-%m-%d %H:%M:%S")]
            })
            summary_df.to_excel(writer, sheet_name='Summary', index=False)
        
        logger.info(f"Data exported to {output_path}")
    
    def search_contacts(self, search_term, field=None):
        """
        Search through extracted contacts
        
        Args:
            search_term (str): Term to search for
            field (str): Specific field to search in, or None for all fields
            
        Returns:
            list: Matching contacts
        """
        if not self.extracted_data:
            return []
        
        df = pd.DataFrame(self.extracted_data)
        
        if field and field in df.columns:
            matches = df[df[field].str.contains(search_term, case=False, na=False)]
        else:
            # Search in all text fields
            text_columns = ['name', 'company', 'job_title', 'services', 'industry']
            mask = pd.Series([False] * len(df))
            
            for col in text_columns:
                if col in df.columns:
                    mask |= df[col].str.contains(search_term, case=False, na=False)
            
            matches = df[mask]
        
        return matches.to_dict('records')
    
    def generate_report(self):
        """
        Generate a summary report of all processed business cards
        
        Returns:
            dict: Summary statistics
        """
        if not self.extracted_data:
            return {}
        
        df = pd.DataFrame(self.extracted_data)
        
        report = {
            'total_cards': len(df),
            'unique_companies': df['company'].nunique(),
            'unique_industries': df['industry'].nunique(),
            'cards_with_email': df['email'].notna().sum(),
            'cards_with_phone': df['phone'].notna().sum(),
            'cards_with_website': df['website'].notna().sum(),
            'most_common_industry': df['industry'].mode().iloc[0] if not df['industry'].mode().empty else 'N/A',
            'processing_date': datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
        
        return report

def main():
    """
    Example usage of the Business Card Analyzer
    """
    # Initialize analyzer
    analyzer = BusinessCardAnalyzer()
    
    # Setup Ollama
    if not analyzer.setup_ollama():
        print("Failed to setup Ollama. Please ensure Ollama is running.")
        return
    
    # Example: Process single business card
    # result = analyzer.process_business_card("path/to/business_card.jpg")
    # print(json.dumps(result, indent=2))
    
    # Example: Process multiple business cards
    # analyzer.process_multiple_cards("path/to/business_cards_folder")
    
    # Export to CSV and Excel
    # analyzer.export_to_csv("extracted_contacts.csv")
    # analyzer.export_to_excel("extracted_contacts.xlsx")
    
    # Search functionality
    # results = analyzer.search_contacts("software", field="industry")
    # print(f"Found {len(results)} matches for 'software' in industry field")
    
    # Generate report
    # report = analyzer.generate_report()
    # print("Processing Report:", json.dumps(report, indent=2))
    
    print("Business Card Analyzer initialized successfully!")
    print("Please uncomment and modify the example usage sections above.")

if __name__ == "__main__":
    main()