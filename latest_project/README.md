# Databricks Setup Instructions

This README provides step-by-step instructions for setting up and running the Databricks project.

## Prerequisites

- Databricks Workspace
- Databricks CLI
- dbt CLI
- Python environment (for running dbt models)

## Project Structure

```
<project_root>/
├── dbt_project.yml
├── profiles.yml
├── models/
│   ├── schema.yml
│   └── <model_name>/
│       └── optimized_sql.sql
├── analyses/
├── tests/
├── seeds/
├── macros/
└── snapshots/
```

## dbt_project.yml

The `dbt_project.yml` file contains Databricks-specific configurations and model overrides.

```yaml
name: 'sample-databricks-dbt'
version: '1.0.0'
config-version: 2

profile: 'sample_databricks_project'

model-paths: ["models"]
analysis-paths: ["analyses"]
test-paths: ["tests"]
seed-paths: ["seeds"]
macro-paths: ["macros"]
snapshot-paths: ["snapshots"]

clean-targets:
  - "target"
  - "dbt_packages"

models:
  sample_databricks_project:
    # Databricks-specific configurations
    +materialized: table
    +file_format: delta
    +partition_by: []
    +liquid_clustering_by: []
    
    # Model-specific overrides
    staging:
      +materialized: view
      +file_format: delta
    
    marts:
      +materialized: table
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]
    
    core:
      +materialized: incremental
      +file_format: delta
      +liquid_clustering_by: ["customer_id"]

vars:
  # Databricks-specific variables
  databricks_warehouse: "your_warehouse_name"
  databricks_catalog: "your_catalog_name"
  databricks_schema: "your_schema_name"

seeds:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]

snapshots:
  sample_databricks_project:
    +file_format: delta
    +liquid_clustering_by: ["id"]
```

## profiles.yml

The `profiles.yml` file contains connection details for Databricks.

```yaml
[profiles]

[profiles.sample_databricks_project]
target: sample_databricks_project

[profiles.sample_databricks_project.connections]
databricks_warehouse: "your_warehouse_name"
databricks_catalog: "your_catalog_name"
databricks_schema: "your_schema_name"
```

## Running dbt Models

1. **Activate your Python environment** (if using one):
   ```bash
   source venv/bin/activate # On Unix/macOS
   source venv/Scripts/activate # On Windows
   ```

2. **Install dbt packages** (if not already installed):
   ```bash
   dbt deps
   ```

3. **Run dbt models** (from the project root):
   ```bash
   dbt run
   ```

4. **Run dbt tests** (from the project root):
   ```bash
   dbt test
   ```

## Troubleshooting

- If you encounter "No profiles found" or "Profile not found" errors, ensure `profiles.yml` is in the correct location and contains the correct profile name.
- Check your Databricks CLI configuration:
  ```bash
  databricks configure --token
  ```
- If you get "databricks_warehouse not found" errors, verify the `databricks_warehouse` variable in `dbt_project.yml` and `profiles.yml`.

## Next Steps

- Explore the generated models in the `models/` directory.
- Run `dbt docs generate` to generate documentation.
- Run `dbt test` to execute tests.
- Modify `dbt_project.yml` and `profiles.yml` to suit your Databricks environment.
