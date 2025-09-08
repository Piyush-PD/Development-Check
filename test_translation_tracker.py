#!/usr/bin/env python3
"""
Test Translation Tracker Agent

This script tests the Translation Tracker Agent to ensure it works correctly
and generates the expected tracking files.
"""

import os
import sys
import tempfile
import shutil
from datetime import datetime

# Add project root to path
sys.path.append('/Users/shrihari.gudapelly/Downloads/databricks_fin')

from agents.translation_tracker import TranslationTrackerAgent
from models.state import WorkflowState

def create_test_state():
    """Create a test state with sample processed models."""
    
    # Create temporary directory for testing
    temp_dir = tempfile.mkdtemp(prefix="translation_test_")
    
    # Create state
    state = WorkflowState(
        git_repo_url='test_repo',
        branch_name='main',
        source_platform='redshift',
        target_platform='databricks',
        output_dir=temp_dir
    )
    
    # Add processed models
    state.processed_models = {
        'roofsnap_sfdc_360_accounts': {
            'name': 'roofsnap_sfdc_360_accounts',
            'original_sql': '''-- Original Redshift SQL
SELECT 
    id AS account_id,
    name AS account_name,
    created_date::DATE AS account_created_date
FROM ec_dbt_staging.sfdc_roofsnap_account
WHERE NOT is_deleted;''',
            'resolved_sql': '''-- Resolved SQL after macro processing
SELECT 
    id AS account_id,
    name AS account_name,
    CAST(created_date AS DATE) AS account_created_date
FROM ec_dbt_staging.sfdc_roofsnap_account
WHERE NOT is_deleted;''',
            'translated_sql': '''-- Translated Databricks SQL
SELECT 
    id AS account_id,
    name AS account_name,
    TRY_CAST(created_date AS DATE) AS account_created_date
FROM workspace.landing.account
WHERE NOT is_deleted;'''
        },
        'roofsnap_sfdc_360_opportunities': {
            'name': 'roofsnap_sfdc_360_opportunities',
            'original_sql': '''-- Original Redshift SQL
SELECT 
    id AS opportunity_id,
    account_id,
    amount::FLOAT AS amount,
    close_date::DATE AS close_date
FROM ec_dbt_staging.sfdc_roofsnap_opportunity
WHERE NOT is_deleted;''',
            'resolved_sql': '''-- Resolved SQL after macro processing
SELECT 
    id AS opportunity_id,
    account_id,
    CAST(amount AS FLOAT) AS amount,
    CAST(close_date AS DATE) AS close_date
FROM ec_dbt_staging.sfdc_roofsnap_opportunity
WHERE NOT is_deleted;''',
            'translated_sql': '''-- Translated Databricks SQL
SELECT 
    id AS opportunity_id,
    account_id,
    TRY_CAST(amount AS DOUBLE) AS amount,
    TRY_CAST(close_date AS DATE) AS close_date
FROM workspace.landing.opportunity
WHERE NOT is_deleted;'''
        }
    }
    
    return state, temp_dir

def test_translation_tracker():
    """Test the Translation Tracker Agent."""
    
    print("🧪 Testing Translation Tracker Agent...")
    
    # Create test state
    state, temp_dir = create_test_state()
    
    try:
        # Initialize tracker
        tracker = TranslationTrackerAgent()
        
        # Run tracker
        print(f"📁 Test directory: {temp_dir}")
        result_state = tracker.run(state)
        
        # Verify tracking directory was created
        tracking_dir = os.path.join(temp_dir, "translation_tracking")
        if not os.path.exists(tracking_dir):
            print("❌ Tracking directory was not created")
            return False
        
        print(f"✅ Tracking directory created: {tracking_dir}")
        
        # Verify tracking files were created
        expected_files = [
            'roofsnap_sfdc_360_accounts_comparison.md',
            'roofsnap_sfdc_360_opportunities_comparison.md'
        ]
        
        created_files = os.listdir(tracking_dir)
        print(f"📄 Created files: {created_files}")
        
        for expected_file in expected_files:
            if expected_file not in created_files:
                print(f"❌ Expected file not created: {expected_file}")
                return False
            
            # Check file content
            file_path = os.path.join(tracking_dir, expected_file)
            with open(file_path, 'r') as f:
                content = f.read()
                
            if len(content) < 100:  # Basic content check
                print(f"❌ File content too short: {expected_file}")
                return False
                
            if "Original Redshift SQL" not in content:
                print(f"❌ Missing original SQL section: {expected_file}")
                return False
                
            if "Final Databricks SQL" not in content:
                print(f"❌ Missing translated SQL section: {expected_file}")
                return False
        
        print("✅ All tracking files created with correct content")
        return True
        
    except Exception as e:
        print(f"❌ Test failed with error: {e}")
        return False
        
    finally:
        # Cleanup
        if os.path.exists(temp_dir):
            shutil.rmtree(temp_dir)
            print(f"🧹 Cleaned up test directory: {temp_dir}")

def test_error_handling():
    """Test error handling scenarios."""
    
    print("🧪 Testing error handling...")
    
    # Test with empty state
    empty_state = WorkflowState(
        git_repo_url='test',
        branch_name='main',
        source_platform='redshift',
        target_platform='databricks'
    )
    
    tracker = TranslationTrackerAgent()
    
    try:
        result = tracker.run(empty_state)
        print("✅ Handled empty processed_models gracefully")
        return True
    except Exception as e:
        print(f"❌ Error handling failed: {e}")
        return False

if __name__ == "__main__":
    print("🚀 Starting Translation Tracker Tests")
    print("=" * 50)
    
    # Run tests
    test1_passed = test_translation_tracker()
    test2_passed = test_error_handling()
    
    print("=" * 50)
    print("📊 Test Results:")
    print(f"   Translation Tracker Test: {'✅ PASSED' if test1_passed else '❌ FAILED'}")
    print(f"   Error Handling Test: {'✅ PASSED' if test2_passed else '❌ FAILED'}")
    
    if test1_passed and test2_passed:
        print("🎉 All tests passed! Translation Tracker is working correctly.")
        sys.exit(0)
    else:
        print("💥 Some tests failed. Check the output above.")
        sys.exit(1)
