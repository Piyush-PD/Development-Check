#!/usr/bin/env python3
"""
Regenerate a sample SQL file with the updated Databricks transformations.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from agents.model_generator import ModelGeneratorAgent
from agents.table_lineage_analyzer import TableLineageAnalyzer

def regenerate_sample_file():
    """Regenerate the roofsnap_sfdc_360_opportunities.sql file with proper transformations."""
    
    # Read the current translated file
    current_file = os.path.join(os.path.dirname(__file__), "latest_project/roofsnap/360/roofsnap_sfdc_360_opportunities.sql")
    
    with open(current_file, 'r') as f:
        current_sql = f.read()
    
    print("🔍 Current file content (first 500 chars):")
    print(current_sql[:500] + "...")
    print("\n" + "="*80 + "\n")
    
    # Create model generator and apply transformations
    model_generator = ModelGeneratorAgent()
    
    # Create a mock model
    mock_model = {
        'name': 'roofsnap_sfdc_360_opportunities',
        'optimized_sql': current_sql
    }
    
    # Get the transformed content
    transformed_sql = model_generator._get_databricks_sql_content(mock_model)
    
    print("🎯 Transformed content for Databricks:")
    print(transformed_sql)
    print("\n" + "="*80 + "\n")
    
    # Write the transformed content to a new file for comparison
    output_file = os.path.join(os.path.dirname(__file__), "roofsnap_sfdc_360_opportunities_databricks.sql")
    
    with open(output_file, 'w') as f:
        f.write("-- Translated from Redshift to Databricks SQL\n")
        f.write("-- Original model: roofsnap_sfdc_360_opportunities\n\n")
        f.write(transformed_sql)
    
    print(f"✅ Generated clean Databricks SQL file: {output_file}")
    print("\n🎯 Key transformations applied:")
    print("1. ✅ Removed {{ config(...) }} blocks")
    print("2. ✅ Replaced {{ ref('...') }} with workspace.default.table_name")
    print("3. ✅ Converted ::type to CAST(... AS TYPE)")
    print("4. ✅ Used try_cast() for sql_date_c and amount fields")
    print("5. ✅ Converted FLOAT to DOUBLE for Databricks")
    
    # Run lineage analysis
    print("\n" + "="*80)
    print("🔍 RUNNING TABLE LINEAGE ANALYSIS")
    print("="*80)
    
    # Use a temporary directory for testing or get from command line args
    if len(sys.argv) > 1:
        project_path = sys.argv[1]
    else:
        project_path = os.path.join(os.path.dirname(__file__), "latest_project")
    analyzer = TableLineageAnalyzer(project_path)
    lineage_results = analyzer.print_lineage_report()
    
    return lineage_results

if __name__ == "__main__":
    regenerate_sample_file()
