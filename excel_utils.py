"""
Excel processing utilities for batch website analysis
"""
import pandas as pd
from typing import List, Dict
import os

def read_companies_from_excel(file_path: str) -> List[str]:
    """
    Read company URLs from Excel file
    
    Args:
        file_path: Path to Excel file
    
    Returns:
        List of company URLs
    """
    try:
        # Read Excel file
        df = pd.read_excel(file_path)
        
        # Look for 'company_url' column (case-insensitive)
        url_column = None
        for col in df.columns:
            if 'company_url' in col.lower() or 'url' in col.lower() or 'website' in col.lower():
                url_column = col
                break
        
        if url_column is None:
            raise ValueError("No 'company_url' or 'url' column found in Excel file")
        
        # Extract URLs and filter out empty values
        urls = df[url_column].dropna().tolist()
        
        # Clean URLs (strip whitespace, ensure http/https)
        cleaned_urls = []
        for url in urls:
            url = str(url).strip()
            if url and not url.startswith('http'):
                url = 'https://' + url
            if url:
                cleaned_urls.append(url)
        
        return cleaned_urls
    
    except Exception as e:
        raise Exception(f"Error reading Excel file: {str(e)}")

def save_results_to_excel(results: Dict[str, Dict], output_path: str) -> str:
    """
    Save analysis results to Excel file
    
    Args:
        results: Dictionary of analysis results keyed by URL
        output_path: Path where Excel file should be saved
    
    Returns:
        Path to saved Excel file
    """
    try:
        # Prepare data for DataFrame
        rows = []
        
        for url, data in results.items():
            # Flatten the nested structure
            row = {
                'Company Name': data.get('company_name', 'Unknown'),
                'Website URL': url,
                'Overall Score': data.get('overall_score', 'N/A'),
                'Security Score': data.get('security_score', 'N/A'),
                'Performance Score': data.get('performance_score', 'N/A'),
                'Contact Email': data.get('contact_email_found', 'Not found'),
                'Email Sent': 'Yes' if data.get('auto_email_status') == 'Sent' else 'No',
            }
            
            # Add technologies as comma-separated string
            technologies = data.get('technologies_found', [])
            if isinstance(technologies, dict):
                # Flatten dict to list
                tech_list = []
                for category, techs in technologies.items():
                    tech_list.extend(techs)
                row['Technologies Found'] = ', '.join(tech_list)
            elif isinstance(technologies, list):
                row['Technologies Found'] = ', '.join(technologies)
            else:
                row['Technologies Found'] = str(technologies)
            
            # Add missing technologies
            missing = data.get('technologies_missing_or_outdated', [])
            row['Missing/Outdated Tech'] = ', '.join(missing) if isinstance(missing, list) else str(missing)
            
            # Add pros and cons
            pros = data.get('pros', [])
            row['Strengths'] = ' | '.join(pros) if isinstance(pros, list) else str(pros)
            
            cons = data.get('cons', [])
            row['Weaknesses'] = ' | '.join(cons) if isinstance(cons, list) else str(cons)
            
            # Add top 3 suggestions
            suggestions = data.get('suggestions', [])
            if isinstance(suggestions, list):
                row['Top Recommendations'] = ' | '.join(suggestions[:3])
            else:
                row['Top Recommendations'] = str(suggestions)
            
            # Security summary
            row['Security Analysis'] = data.get('security_analysis', '')[:200] + '...' if len(data.get('security_analysis', '')) > 200 else data.get('security_analysis', '')
            
            rows.append(row)
        
        # Create DataFrame
        df = pd.DataFrame(rows)
        
        # Save to Excel with formatting
        with pd.ExcelWriter(output_path, engine='openpyxl') as writer:
            df.to_excel(writer, sheet_name='Analysis Results', index=False)
            
            # Get the workbook and worksheet
            workbook = writer.book
            worksheet = writer.sheets['Analysis Results']
            
            # Auto-adjust column widths
            for column in worksheet.columns:
                max_length = 0
                column_letter = column[0].column_letter
                for cell in column:
                    try:
                        if len(str(cell.value)) > max_length:
                            max_length = len(cell.value)
                    except:
                        pass
                adjusted_width = min(max_length + 2, 50)  # Cap at 50
                worksheet.column_dimensions[column_letter].width = adjusted_width
        
        return output_path
    
    except Exception as e:
        raise Exception(f"Error saving Excel file: {str(e)}")

def create_sample_excel(output_path: str) -> str:
    """
    Create a sample Excel file with example company URLs
    
    Args:
        output_path: Path where sample file should be saved
    
    Returns:
        Path to created file
    """
    sample_data = {
        'company_url': [
            'https://www.tcs.com',
            'https://www.infosys.com',
            'https://www.guvi.in',
            'https://www.wipro.com',
            'https://www.hcl.com'
        ]
    }
    
    df = pd.DataFrame(sample_data)
    df.to_excel(output_path, index=False)
    
    return output_path
