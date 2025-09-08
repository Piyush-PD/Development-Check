import os
import json
from typing import Dict, Any, Optional
from datetime import datetime

class TranslationTrackerAgent:
    """Agent responsible for tracking and documenting SQL translation process."""
    
    def __init__(self, llm=None):
        """Initialize the Translation Tracker Agent."""
        self.llm = llm
    
    def run(self, state):
        """Execute the translation tracker agent logic."""
        
        # Get all processed models from state
        processed_models = getattr(state, 'processed_models', {}) or {}
        
        if not processed_models:
            print("⚠️ Translation Tracker: No processed models found in state")
            return state
        
        print(f"Translation Tracker processing {len(processed_models)} models")
        
        # Create tracking files for each model
        for model_name, model_data in processed_models.items():
            print(f"📊 Creating tracking files for: {model_name}")
            self._create_tracking_files(state, model_data)
        
        print(f"Translation Tracker completed for all models")
        return state
    
    def _create_tracking_files(self, state, model):
        """Create comparison file showing original vs translated SQL."""
        model_name = model['name']
        
        # Get the translated project directory with proper fallbacks
        base_dir = None
        
        # Get the base directory from state
        if not state.output_dir:
            raise ValueError("No output directory found in state")
        base_dir = state.output_dir
        
        # Ensure base_dir is a string
        if not isinstance(base_dir, str):
            base_dir = str(base_dir) if base_dir else "/tmp/translation_fallback"
        
        print(f"📁 Using base directory: {base_dir}")
        
        # Create tracking directory
        tracking_dir = os.path.join(base_dir, "translation_tracking")
        os.makedirs(tracking_dir, exist_ok=True)
        
        # Get SQL versions
        original_sql = model.get('original_sql', model.get('sql_content', ''))
        resolved_sql = model.get('resolved_sql', '')
        translated_sql = model.get('translated_sql', '')
        
        # Create only the comparison file
        self._create_comparison_file(tracking_dir, model_name, {
            'original': original_sql,
            'resolved': resolved_sql,
            'translated': translated_sql
        })
    
    def _write_sql_file(self, file_path: str, sql_content: str, description: str, model_name: str):
        """Write SQL content to a file with proper header."""
        header = f"""-- {description}
-- Model: {model_name}
-- Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
-- ================================================================

"""
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(header + sql_content.strip())
        
        print(f"📁 Created tracking file: {os.path.basename(file_path)}")
    
    def _create_comparison_file(self, tracking_dir: str, model_name: str, sql_versions: Dict[str, str]):
        """Create a side-by-side comparison file."""
        comparison_file = os.path.join(tracking_dir, f"{model_name}_comparison.md")
        
        content = f"""# SQL Translation Comparison: {model_name}

Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

## Translation Flow

```
Original Redshift → Macro Resolution → Final Databricks
```

---

## 1. Original Redshift SQL

```sql
{sql_versions.get('original', 'N/A')}
```

---

## 2. Resolved SQL (After Macro Processing)

```sql
{sql_versions.get('resolved', 'N/A')}
```

---

## 3. Final Databricks SQL

```sql
{sql_versions.get('translated', 'N/A')}
```

---

## Key Changes Summary

### Platform Migration
- **From**: Redshift
- **To**: Databricks

### Major Transformations
- Table references: `ref()` → `workspace.landing.table_name`
- Date casting: `CAST()` → `TRY_CAST()` for safety
- Platform-specific syntax adaptations

### Schema Compliance
- Only references 3 valid tables: account, opportunity, lead
- Removes non-existent table/column references
- Uses NULL for unavailable columns

"""
        
        with open(comparison_file, 'w', encoding='utf-8') as f:
            f.write(content)
        
        print(f"📊 Created comparison file: {os.path.basename(comparison_file)}")
