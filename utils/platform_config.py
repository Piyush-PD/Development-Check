"""
Platform Configuration System for Universal DBT Translation

This module provides platform-specific configurations including:
- Data type mappings
- Function translations
- SQL syntax differences
- Platform-specific features and limitations
"""

from typing import Dict, List, Any, Callable
import re

class PlatformConfig:
    """Base class for platform-specific configurations."""
    
    def __init__(self, platform_name: str):
        self.platform_name = platform_name
        self.data_types = {}
        self.functions = {}
        self.syntax_rules = {}
        self.features = {}
        self.limitations = []
    
    def get_data_type_mapping(self, source_type: str) -> str:
        """Get the target platform equivalent of a source data type."""
        return self.data_types.get(source_type.lower(), source_type)
    
    def get_function_mapping(self, source_func: str) -> str:
        """Get the target platform equivalent of a source function."""
        return self.functions.get(source_func.lower(), source_func)
    
    def apply_syntax_rules(self, sql: str) -> str:
        """Apply platform-specific syntax rules to SQL."""
        for pattern, replacement in self.syntax_rules.items():
            if callable(replacement):
                sql = replacement(sql)
            else:
                sql = re.sub(pattern, replacement, sql, flags=re.IGNORECASE)
        return sql

class RedshiftConfig(PlatformConfig):
    """Redshift-specific configuration."""
    
    def __init__(self):
        super().__init__("redshift")
        self.data_types = {
            "varchar": "varchar",
            "char": "char",
            "text": "text",
            "integer": "integer",
            "int": "int",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "numeric",
            "double precision": "double precision",
            "real": "real",
            "boolean": "boolean",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamptz",
            "time": "time",
            "timetz": "timetz"
        }
        
        self.functions = {
            "getdate()": "getdate()",
            "current_date()": "current_date()",
            "sysdate": "sysdate",
            "nvl": "coalesce",
            "convert": "cast",
            "convert_timezone": "convert_timezone",
            "datediff": "datediff",
            "dateadd": "dateadd",
            "trunc": "trunc",
            "substr": "substring",
            "to_char": "to_char",
            "to_date": "to_date"
        }
        
        self.features = {
            "columnar_storage": True,
            "massively_parallel": True,
            "sql_compliance": "ANSI SQL:2008",
            "diststyle": True,
            "sortkey": True,
            "vacuum": True,
            "analyze": True
        }

class DatabricksConfig(PlatformConfig):
    """Databricks-specific configuration."""
    
    def __init__(self):
        super().__init__("databricks")
        self.data_types = {
            "varchar": "string",
            "char": "string",
            "text": "string",
            "integer": "int",
            "int": "int",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "decimal",
            "double precision": "double",
            "real": "float",
            "boolean": "boolean",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamp",
            "time": "string",  # Databricks doesn't have TIME type
            "timetz": "string"  # Databricks doesn't have TIMETZ type
        }
        
        self.functions = {
            "getdate()": "current_timestamp()",
            "current_date()": "current_date()",
            "sysdate": "current_date()",
            "nvl": "coalesce",
            "convert": "cast",
            "convert_timezone": "from_utc_timestamp",
            "datediff": "datediff",
            "dateadd": "date_add",
            "trunc": "truncate",
            "substr": "substring",
            "to_char": "date_format",
            "to_date": "to_date"
        }
        
        self.syntax_rules = {
            r"VACUUM\s+": lambda sql: re.sub(r"VACUUM\s+.*?;?", "", sql, flags=re.IGNORECASE),
            r"ANALYZE\s+": lambda sql: re.sub(r"ANALYZE\s+.*?;?", "", sql, flags=re.IGNORECASE),
            r"DISTSTYLE\s+": lambda sql: re.sub(r"DISTSTYLE\s+\w+", "", sql, flags=re.IGNORECASE),
            r"SORTKEY\s+": lambda sql: re.sub(r"SORTKEY\s+\([^)]*\)", "", sql, flags=re.IGNORECASE)
        }
        
        self.features = {
            "delta_lake": True,
            "ml_runtime": True,
            "unified_analytics": True,
            "sql_warehouse": True,
            "auto_optimization": True,
            "z_order": True
        }
        
        self.limitations = [
            "No VACUUM command (auto-optimization instead)",
            "No DISTSTYLE or SORTKEY (auto-optimization)",
            "TIME types converted to STRING",
            "Limited timezone functions"
        ]

class SnowflakeConfig(PlatformConfig):
    """Snowflake-specific configuration."""
    
    def __init__(self):
        super().__init__("snowflake")
        self.data_types = {
            "varchar": "varchar",
            "char": "char",
            "text": "text",
            "integer": "integer",
            "int": "integer",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "numeric",
            "double precision": "double",
            "real": "real",
            "boolean": "boolean",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamp_tz",
            "time": "time",
            "timetz": "time_tz"
        }
        
        self.functions = {
            "getdate()": "current_timestamp()",
            "current_date()": "current_date()",
            "sysdate": "current_date()",
            "nvl": "coalesce",
            "convert": "cast",
            "convert_timezone": "convert_timezone",
            "datediff": "datediff",
            "dateadd": "dateadd",
            "trunc": "trunc",
            "substr": "substring",
            "to_char": "to_char",
            "to_date": "to_date"
        }
        
        self.features = {
            "multi_cloud": True,
            "auto_scaling": True,
            "time_travel": True,
            "zero_copy_cloning": True,
            "snowpipe": True,
            "streams": True
        }

class BigQueryConfig(PlatformConfig):
    """BigQuery-specific configuration."""
    
    def __init__(self):
        super().__init__("bigquery")
        self.data_types = {
            "varchar": "string",
            "char": "string",
            "text": "string",
            "integer": "int64",
            "int": "int64",
            "bigint": "int64",
            "smallint": "int64",
            "decimal": "numeric",
            "numeric": "numeric",
            "double precision": "float64",
            "real": "float64",
            "boolean": "bool",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamp",
            "time": "time",
            "timetz": "time"
        }
        
        self.functions = {
            "getdate()": "current_timestamp()",
            "current_date()": "current_date()",
            "sysdate": "current_date()",
            "nvl": "coalesce",
            "convert": "cast",
            "convert_timezone": "datetime",
            "datediff": "date_diff",
            "dateadd": "date_add",
            "trunc": "trunc",
            "substr": "substr",
            "to_char": "format_datetime",
            "to_date": "parse_date"
        }
        
        self.syntax_rules = {
            r"FROM\s+(\w+)": lambda sql: re.sub(r"FROM\s+(\w+)", r"FROM `\1`", sql, flags=re.IGNORECASE),
            r"JOIN\s+(\w+)": lambda sql: re.sub(r"JOIN\s+(\w+)", r"JOIN `\1`", sql, flags=re.IGNORECASE)
        }
        
        self.features = {
            "serverless": True,
            "ml_integration": True,
            "geospatial": True,
            "cost_optimization": True,
            "partitioning": True,
            "clustering": True
        }

class PostgresConfig(PlatformConfig):
    """PostgreSQL-specific configuration."""
    
    def __init__(self):
        super().__init__("postgres")
        self.data_types = {
            "varchar": "varchar",
            "char": "char",
            "text": "text",
            "integer": "integer",
            "int": "integer",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "numeric",
            "double precision": "double precision",
            "real": "real",
            "boolean": "boolean",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamp with time zone",
            "time": "time",
            "timetz": "time with time zone"
        }
        
        self.functions = {
            "getdate()": "current_timestamp()",
            "current_date()": "current_date()",
            "sysdate": "current_date()",
            "nvl": "coalesce",
            "convert": "cast",
            "convert_timezone": "timezone",
            "datediff": "date_part",
            "dateadd": "date + interval",
            "trunc": "trunc",
            "substr": "substring",
            "to_char": "to_char",
            "to_date": "to_date"
        }
        
        self.features = {
            "acid_compliance": True,
            "extensibility": True,
            "json_support": True,
            "full_text_search": True,
            "partitioning": True,
            "parallel_query": True
        }

class MySQLConfig(PlatformConfig):
    """MySQL-specific configuration."""
    
    def __init__(self):
        super().__init__("mysql")
        self.data_types = {
            "varchar": "varchar",
            "char": "char",
            "text": "text",
            "integer": "int",
            "int": "int",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "decimal",
            "double precision": "double",
            "real": "float",
            "boolean": "tinyint(1)",
            "date": "date",
            "timestamp": "timestamp",
            "timestamptz": "timestamp",
            "time": "time",
            "timetz": "time"
        }
        
        self.functions = {
            "getdate()": "now()",
            "current_date()": "curdate()",
            "sysdate": "now()",
            "nvl": "ifnull",
            "convert": "cast",
            "convert_timezone": "convert_tz",
            "datediff": "datediff",
            "dateadd": "date_add",
            "trunc": "truncate",
            "substr": "substring",
            "to_char": "date_format",
            "to_date": "str_to_date"
        }
        
        self.features = {
            "acid_compliance": True,
            "replication": True,
            "partitioning": True,
            "stored_procedures": True,
            "triggers": True,
            "views": True
        }

class SQLServerConfig(PlatformConfig):
    """SQL Server-specific configuration."""
    
    def __init__(self):
        super().__init__("sqlserver")
        self.data_types = {
            "varchar": "varchar",
            "char": "char",
            "text": "text",
            "integer": "int",
            "int": "int",
            "bigint": "bigint",
            "smallint": "smallint",
            "decimal": "decimal",
            "numeric": "numeric",
            "double precision": "float",
            "real": "real",
            "boolean": "bit",
            "date": "date",
            "timestamp": "datetime2",
            "timestamptz": "datetimeoffset",
            "time": "time",
            "timetz": "time"
        }
        
        self.functions = {
            "getdate()": "getdate()",
            "current_date()": "cast(getdate() as date)",
            "sysdate": "getdate()",
            "nvl": "isnull",
            "convert": "cast",
            "convert_timezone": "switchoffset",
            "datediff": "datediff",
            "dateadd": "dateadd",
            "trunc": "cast",
            "substr": "substring",
            "to_char": "format",
            "to_date": "cast"
        }
        
        self.features = {
            "acid_compliance": True,
            "clustering": True,
            "mirroring": True,
            "always_on": True,
            "partitioning": True,
            "compression": True
        }

# Platform registry
PLATFORM_CONFIGS = {
    "redshift": RedshiftConfig(),
    "databricks": DatabricksConfig(),
    "snowflake": SnowflakeConfig(),
    "bigquery": BigQueryConfig(),
    "postgres": PostgresConfig(),
    "mysql": MySQLConfig(),
    "sqlserver": SQLServerConfig()
}

def get_platform_config(platform_name: str) -> PlatformConfig:
    """Get platform configuration by name."""
    platform_name = platform_name.lower()
    if platform_name not in PLATFORM_CONFIGS:
        raise ValueError(f"Unsupported platform: {platform_name}")
    return PLATFORM_CONFIGS[platform_name]

def get_translation_mapping(source_platform: str, target_platform: str) -> Dict[str, Any]:
    """Get translation mapping between two platforms."""
    source_config = get_platform_config(source_platform)
    target_config = get_platform_config(target_platform)
    
    return {
        "source_platform": source_platform,
        "target_platform": target_platform,
        "data_type_mappings": {
            source_type: target_config.get_data_type_mapping(source_type)
            for source_type in source_config.data_types.values()
        },
        "function_mappings": {
            source_func: target_config.get_function_mapping(source_func)
            for source_func in source_config.functions.values()
        },
        "syntax_rules": target_config.syntax_rules,
        "features": target_config.features,
        "limitations": target_config.limitations
    } 