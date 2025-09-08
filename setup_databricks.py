#!/usr/bin/env python3
"""
Setup script for Databricks notebook executor.
Installs dependencies and provides setup instructions.
"""

import subprocess
import sys
import os

def install_dependencies():
    """Install required dependencies."""
    print("📦 Installing Databricks CLI and dependencies...")
    
    try:
        # Install databricks-cli
        subprocess.check_call([sys.executable, "-m", "pip", "install", "databricks-cli==0.18.0"])
        print("✅ Databricks CLI installed successfully")
        
        # Install requests if not already installed
        subprocess.check_call([sys.executable, "-m", "pip", "install", "requests==2.31.0"])
        print("✅ Requests library installed successfully")
        
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Error installing dependencies: {e}")
        return False

def setup_authentication():
    """Provide instructions for setting up authentication."""
    print("\n🔐 DATABRICKS AUTHENTICATION SETUP")
    print("="*50)
    print("1. Get your Personal Access Token (PAT) from Databricks:")
    print("   - Go to https://dbc-f72c8379-23b9.cloud.databricks.com")
    print("   - Click on your profile (top right)")
    print("   - Go to 'User Settings'")
    print("   - Click 'Developer' tab")
    print("   - Click 'Manage' next to 'Access tokens'")
    print("   - Click 'Generate new token'")
    print("   - Copy the generated token")
    print()
    print("2. Set the environment variable:")
    print("   export DATABRICKS_TOKEN='your_token_here'")
    print()
    print("3. Or create a .env file in this directory with:")
    print("   DATABRICKS_TOKEN=your_token_here")
    print()

def create_env_template():
    """Create a .env template file."""
    env_template = """# Databricks Configuration
DATABRICKS_TOKEN=your_personal_access_token_here
DATABRICKS_WORKSPACE_URL=https://dbc-f72c8379-23b9.cloud.databricks.com
"""
    
    # Use current directory for .env.template
    env_file = os.path.join(os.path.dirname(__file__), ".env.template")
    with open(env_file, 'w') as f:
        f.write(env_template)
    
    print(f"📄 Created environment template: {env_file}")
    print("   Copy this to .env and add your actual token")

def main():
    """Main setup function."""
    print("🚀 Databricks Notebook Executor Setup")
    print("="*40)
    
    # Install dependencies
    if not install_dependencies():
        print("❌ Setup failed - could not install dependencies")
        return
    
    # Create environment template
    create_env_template()
    
    # Show authentication setup
    setup_authentication()
    
    print("\n✅ Setup completed!")
    print("\nNext steps:")
    print("1. Set your DATABRICKS_TOKEN environment variable")
    print("2. Run: python databricks_notebook_executor.py")

if __name__ == "__main__":
    main()
