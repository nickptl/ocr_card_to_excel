"""
Simple usage example for Business Card Analyzer
Run this script after setting up Ollama and installing dependencies
"""

import os
import json
from business_card_analyzer import BusinessCardAnalyzer

def main():
    print("🔍 Business Card Analyzer - Example Usage")
    print("=" * 50)
    
    # Initialize the analyzer
    print("1. Initializing Business Card Analyzer...")
    analyzer = BusinessCardAnalyzer()
    
    # Setup Ollama
    print("2. Setting up Ollama and Llama 3...")
    if not analyzer.setup_ollama():
        print("❌ Failed to setup Ollama. Please ensure:")
        print("   - Ollama is installed and running (ollama serve)")
        print("   - Llama 3 model is available (ollama pull llama3)")
        return
    
    print("✅ Ollama setup successful!")
    
    # Create directories if they don't exist
    os.makedirs("business_cards", exist_ok=True)
    os.makedirs("output", exist_ok=True)
    
    # Check for business card images
    business_cards_dir = "business_cards"
    supported_formats = ('.png', '.jpg', '.jpeg', '.tiff', '.bmp')
    card_files = [f for f in os.listdir(business_cards_dir) 
                  if f.lower().endswith(supported_formats)]
    
    if not card_files:
        print(f"\n📁 No business card images found in '{business_cards_dir}' folder")
        print("Please add some business card images (.jpg, .png, .tiff, .bmp) to the folder and run again.")
        
        # Create a sample structure guide
        print("\n📋 Expected folder structure:")
        print("project/")
        print("├── business_card_analyzer.py")
        print("├── usage_example.py")
        print("├── business_cards/")
        print("│   ├── card1.jpg")
        print("│   ├── card2.png")
        print("│   └── card3.jpeg")
        print("└── output/")
        return
    
    print(f"\n📸 Found {len(card_files)} business card images")
    
    # Process each business card
    print("\n3. Processing business cards...")
    for i, card_file in enumerate(card_files, 1):
        print(f"   Processing card {i}/{len(card_files)}: {card_file}")
        
        card_path = os.path.join(business_cards_dir, card_file)
        result = analyzer.process_business_card(card_path)
        
        if result:
            print(f"   ✅ Successfully processed: {result.get('name', 'Unknown')}")
            print(f"      Company: {result.get('company', 'N/A')}")
            print(f"      Email: {result.get('email', 'N/A')}")
        else:
            print(f"   ❌ Failed to process {card_file}")
    
    # Export results
    print("\n4. Exporting results...")
    
    if analyzer.extracted_data:
        # Export to CSV
        csv_path = "output/business_contacts.csv"
        analyzer.export_to_csv(csv_path)
        print(f"   📄 CSV exported: {csv_path}")
        
        # Export to Excel
        excel_path = "output/business_contacts.xlsx"
        analyzer.export_to_excel(excel_path)
        print(f"   📊 Excel exported: {excel_path}")
        
        # Generate and display summary report
        print("\n5. Summary Report:")
        report = analyzer.generate_report()
        print(f"   📈 Total cards processed: {report.get('total_cards', 0)}")
        print(f"   🏢 Unique companies: {report.get('unique_companies', 0)}")
        print(f"   🏭 Unique industries: {report.get('unique_industries', 0)}")
        print(f"   📧 Cards with email: {report.get('cards_with_email', 0)}")
        print(f"   📞 Cards with phone: {report.get('cards_with_phone', 0)}")
        print(f"   🌐 Cards with website: {report.get('cards_with_website', 0)}")
        
        if report.get('most_common_industry') != 'N/A':
            print(f"   🎯 Most common industry: {report.get('most_common_industry')}")
        
        # Demonstrate search functionality
        print("\n6. Search Examples:")
        
        # Search for tech companies
        tech_results = analyzer.search_contacts("tech", field="industry")
        if tech_results:
            print(f"   🔍 Found {len(tech_results)} tech-related contacts")
        
        # Search for contacts with email
        email_results = [contact for contact in analyzer.extracted_data 
                        if contact.get('email') and contact['email'].strip()]
        print(f"   📧 Contacts with email addresses: {len(email_results)}")
        
        # Display first few contacts
        print("\n7. Sample Extracted Data:")
        for i, contact in enumerate(analyzer.extracted_data[:3]):
            print(f"   Contact {i+1}:")
            print(f"      Name: {contact.get('name', 'N/A')}")
            print(f"      Company: {contact.get('company', 'N/A')}")
            print(f"      Title: {contact.get('job_title', 'N/A')}")
            print(f"      Email: {contact.get('email', 'N/A')}")
            print(f"      Phone: {contact.get('phone', 'N/A')}")
            print()
        
        if len(analyzer.extracted_data) > 3:
            print(f"   ... and {len(analyzer.extracted_data) - 3} more contacts")
        
    else:
        print("   ❌ No data was successfully extracted")
    
    print("\n✨ Processing complete!")
    print(f"Check the 'output' folder for your CSV and Excel files.")

def interactive_search():
    """Interactive search functionality"""
    analyzer = BusinessCardAnalyzer()
    
    # Load existing data if available
    try:
        import pandas as pd
        df = pd.read_csv("output/business_contacts.csv")
        analyzer.extracted_data = df.to_dict('records')
        print(f"Loaded {len(analyzer.extracted_data)} contacts from previous session")
    except FileNotFoundError:
        print("No existing data found. Please run the main processing first.")
        return
    
    while True:
        print("\n🔍 Interactive Search")
        print("1. Search by name")
        print("2. Search by company")
        print("3. Search by industry")
        print("4. Search all fields")
        print("5. Exit")
        
        choice = input("\nEnter your choice (1-5): ").strip()
        
        if choice == '1':
            search_term = input("Enter name to search: ").strip()
            results = analyzer.search_contacts(search_term, field="name")
        elif choice == '2':
            search_term = input("Enter company to search: ").strip()
            results = analyzer.search_contacts(search_term, field="company")
        elif choice == '3':
            search_term = input("Enter industry to search: ").strip()
            results = analyzer.search_contacts(search_term, field="industry")
        elif choice == '4':
            search_term = input("Enter search term: ").strip()
            results = analyzer.search_contacts(search_term)
        elif choice == '5':
            break
        else:
            print("Invalid choice. Please try again.")
            continue
        
        if results:
            print(f"\n📋 Found {len(results)} matching contacts:")
            for i, contact in enumerate(results, 1):
                print(f"{i}. {contact.get('name', 'N/A')} - {contact.get('company', 'N/A')}")
                print(f"   📧 {contact.get('email', 'N/A')}")
                print(f"   📞 {contact.get('phone', 'N/A')}")
        else:
            print("No matching contacts found.")

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1 and sys.argv[1] == "search":
        interactive_search()
    else:
        main()
        
        # Ask if user wants to try interactive search
        if input("\nWould you like to try interactive search? (y/n): ").lower().startswith('y'):
            interactive_search()