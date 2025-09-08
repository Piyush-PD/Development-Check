"""
Table Lineage Analyzer Agent
Analyzes SQL files to extract source tables and generate lineage graphs
"""

import os
import re
import json
from typing import Dict, List, Set, Tuple
from pathlib import Path
import networkx as nx
from collections import defaultdict


class TableLineageAnalyzer:
    def __init__(self, project_path: str):
        self.project_path = project_path
        self.source_tables = {'opportunity', 'account', 'lead'}  # Known source tables
        self.lineage_graph = nx.DiGraph()
        self.table_dependencies = defaultdict(set)
        self.sql_files = []
        
    def find_sql_files(self) -> List[str]:
        """Find all SQL files in the project directory"""
        sql_files = []
        for root, dirs, files in os.walk(self.project_path):
            for file in files:
                if file.endswith('.sql'):
                    sql_files.append(os.path.join(root, file))
        self.sql_files = sql_files
        return sql_files
    
    def extract_tables_from_sql(self, sql_content: str) -> Tuple[Set[str], Set[str]]:
        """Extract source tables and derived tables from SQL content"""
        source_tables = set()
        derived_tables = set()
        
        # Clean SQL content
        sql_content = re.sub(r'--.*', '', sql_content)  # Remove comments
        sql_content = re.sub(r'/\*.*?\*/', '', sql_content, flags=re.DOTALL)  # Remove block comments
        
        # Find FROM and JOIN clauses
        from_pattern = r'FROM\s+([^\s\(\),]+(?:\.[^\s\(\),]+)*)'
        join_pattern = r'(?:LEFT\s+JOIN|RIGHT\s+JOIN|INNER\s+JOIN|JOIN)\s+([^\s\(\),]+(?:\.[^\s\(\),]+)*)'
        
        # Extract table references
        from_matches = re.findall(from_pattern, sql_content, re.IGNORECASE)
        join_matches = re.findall(join_pattern, sql_content, re.IGNORECASE)
        
        all_table_refs = from_matches + join_matches
        
        for table_ref in all_table_refs:
            table_ref = table_ref.strip()
            
            # Parse table reference (workspace.schema.table or schema.table or table)
            parts = table_ref.split('.')
            if len(parts) >= 2:
                table_name = parts[-1]  # Last part is table name
                schema = parts[-2] if len(parts) >= 2 else None
                
                # Determine if it's a source table or derived table
                if schema == 'landing' or table_name in self.source_tables:
                    source_tables.add(table_name)
                elif schema in ['default', 'staging'] or not schema:
                    derived_tables.add(table_name)
            else:
                # Single table name
                if table_ref in self.source_tables:
                    source_tables.add(table_ref)
                else:
                    derived_tables.add(table_ref)
        
        return source_tables, derived_tables
    
    def analyze_file(self, file_path: str) -> Dict:
        """Analyze a single SQL file"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                sql_content = f.read()
        except Exception as e:
            return {
                'file': file_path,
                'error': str(e),
                'source_tables': [],
                'derived_tables': []
            }
        
        source_tables, derived_tables = self.extract_tables_from_sql(sql_content)
        
        # Get model name from file path
        model_name = Path(file_path).stem
        
        # Add to lineage graph
        self.lineage_graph.add_node(model_name, type='model', file_path=file_path)
        
        # Add source table dependencies
        for source_table in source_tables:
            self.lineage_graph.add_node(source_table, type='source')
            self.lineage_graph.add_edge(source_table, model_name)
            self.table_dependencies[model_name].add(source_table)
        
        # Add derived table dependencies
        for derived_table in derived_tables:
            if derived_table != model_name:  # Don't add self-reference
                self.lineage_graph.add_node(derived_table, type='derived')
                self.lineage_graph.add_edge(derived_table, model_name)
                self.table_dependencies[model_name].add(derived_table)
        
        return {
            'file': file_path,
            'model_name': model_name,
            'source_tables': list(source_tables),
            'derived_tables': list(derived_tables),
            'total_dependencies': len(source_tables) + len(derived_tables)
        }
    
    def analyze_all_files(self) -> Dict:
        """Analyze all SQL files in the project"""
        sql_files = self.find_sql_files()
        results = {
            'total_files': len(sql_files),
            'files_analyzed': [],
            'source_tables_used': set(),
            'derived_tables': set(),
            'lineage_summary': {}
        }
        
        for file_path in sql_files:
            file_result = self.analyze_file(file_path)
            results['files_analyzed'].append(file_result)
            
            if 'source_tables' in file_result:
                results['source_tables_used'].update(file_result['source_tables'])
            if 'derived_tables' in file_result:
                results['derived_tables'].update(file_result['derived_tables'])
        
        # Convert sets to lists for JSON serialization
        results['source_tables_used'] = list(results['source_tables_used'])
        results['derived_tables'] = list(results['derived_tables'])
        
        # Generate lineage summary
        results['lineage_summary'] = self.generate_lineage_summary()
        
        return results
    
    def generate_lineage_summary(self) -> Dict:
        """Generate a summary of the lineage graph"""
        summary = {
            'total_nodes': self.lineage_graph.number_of_nodes(),
            'total_edges': self.lineage_graph.number_of_edges(),
            'source_tables': [],
            'models': [],
            'dependencies': {}
        }
        
        for node, data in self.lineage_graph.nodes(data=True):
            if data.get('type') == 'source':
                summary['source_tables'].append(node)
            elif data.get('type') == 'model':
                summary['models'].append(node)
        
        # Generate dependency mapping
        for model in summary['models']:
            dependencies = list(self.table_dependencies.get(model, []))
            if dependencies:
                summary['dependencies'][model] = dependencies
        
        return summary
    
    def generate_html_lineage_graph(self, output_path: str = None) -> str:
        """Generate an HTML visualization of the lineage graph"""
        if not output_path:
            output_path = os.path.join(self.project_path, 'validation-artifacts', 'lineage_graph.html')
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        # Prepare nodes and edges for vis.js
        nodes = []
        edges = []
        
        # Color mapping for different node types
        color_map = {
            'source': '#4CAF50',    # Green for source tables
            'model': '#2196F3',     # Blue for models
            'derived': '#FF9800'    # Orange for derived tables
        }
        
        for node, data in self.lineage_graph.nodes(data=True):
            node_type = data.get('type', 'unknown')
            nodes.append({
                'id': node,
                'label': node,
                'color': color_map.get(node_type, '#9E9E9E'),
                'shape': 'box' if node_type == 'source' else 'ellipse',
                'title': f"Type: {node_type}\nTable: {node}"
            })
        
        for source, target in self.lineage_graph.edges():
            edges.append({
                'from': source,
                'to': target,
                'arrows': 'to'
            })
        
        html_content = f"""
<!DOCTYPE html>
<html>
<head>
    <title>Table Lineage Graph</title>
    <script type="text/javascript" src="../lib/vis-9.1.2/vis-network.min.js"></script>
    <link href="../lib/vis-9.1.2/vis-network.css" rel="stylesheet" type="text/css" />
    <style>
        body {{ font-family: Arial, sans-serif; margin: 20px; }}
        #mynetworkid {{ width: 100%; height: 600px; border: 1px solid lightgray; }}
        .legend {{ margin-top: 20px; }}
        .legend-item {{ display: inline-block; margin-right: 20px; }}
        .legend-color {{ width: 20px; height: 20px; display: inline-block; margin-right: 5px; }}
        .stats {{ background: #f5f5f5; padding: 15px; margin-bottom: 20px; border-radius: 5px; }}
    </style>
</head>
<body>
    <h1>Table Lineage Graph</h1>
    
    <div class="stats">
        <h3>Lineage Statistics</h3>
        <p><strong>Total Nodes:</strong> {self.lineage_graph.number_of_nodes()}</p>
        <p><strong>Total Edges:</strong> {self.lineage_graph.number_of_edges()}</p>
        <p><strong>Source Tables:</strong> {len([n for n, d in self.lineage_graph.nodes(data=True) if d.get('type') == 'source'])}</p>
        <p><strong>Models:</strong> {len([n for n, d in self.lineage_graph.nodes(data=True) if d.get('type') == 'model'])}</p>
    </div>
    
    <div id="mynetworkid"></div>
    
    <div class="legend">
        <h3>Legend</h3>
        <div class="legend-item">
            <span class="legend-color" style="background-color: #4CAF50;"></span>
            Source Tables
        </div>
        <div class="legend-item">
            <span class="legend-color" style="background-color: #2196F3;"></span>
            Models
        </div>
        <div class="legend-item">
            <span class="legend-color" style="background-color: #FF9800;"></span>
            Derived Tables
        </div>
    </div>

    <script type="text/javascript">
        var nodes = new vis.DataSet({json.dumps(nodes)});
        var edges = new vis.DataSet({json.dumps(edges)});
        var container = document.getElementById('mynetworkid');
        var data = {{
            nodes: nodes,
            edges: edges
        }};
        var options = {{
            layout: {{
                hierarchical: {{
                    direction: 'UD',
                    sortMethod: 'directed'
                }}
            }},
            physics: {{
                enabled: false
            }},
            nodes: {{
                font: {{ size: 14 }},
                margin: 10
            }},
            edges: {{
                font: {{ size: 12 }},
                smooth: {{ type: 'cubicBezier' }}
            }}
        }};
        var network = new vis.Network(container, data, options);
    </script>
</body>
</html>
        """
        
        with open(output_path, 'w', encoding='utf-8') as f:
            f.write(html_content)
        
        return output_path
    
    def print_lineage_report(self):
        """Print a detailed lineage report to console"""
        results = self.analyze_all_files()
        
        print("\n" + "="*80)
        print("📊 TABLE LINEAGE ANALYSIS REPORT")
        print("="*80)
        
        print(f"\n📁 Project Path: {self.project_path}")
        print(f"📄 Total SQL Files: {results['total_files']}")
        
        print(f"\n🗃️  Source Tables Used:")
        for table in sorted(results['source_tables_used']):
            print(f"   • {table}")
        
        if results['derived_tables']:
            print(f"\n🔄 Derived Tables:")
            for table in sorted(results['derived_tables']):
                print(f"   • {table}")
        
        print(f"\n📈 Lineage Summary:")
        summary = results['lineage_summary']
        print(f"   • Total Nodes: {summary['total_nodes']}")
        print(f"   • Total Edges: {summary['total_edges']}")
        print(f"   • Models: {len(summary['models'])}")
        
        print(f"\n🔗 Dependencies:")
        for model, deps in summary['dependencies'].items():
            print(f"   • {model} → {', '.join(deps)}")
        
        print(f"\n📋 File Analysis:")
        for file_info in results['files_analyzed']:
            if 'error' not in file_info:
                print(f"   • {file_info['model_name']}: {file_info['total_dependencies']} dependencies")
        
        # Generate HTML visualization
        html_path = self.generate_html_lineage_graph()
        print(f"\n🌐 Lineage graph saved to: {html_path}")
        
        return results


def main():
    """Main function for testing the analyzer"""
    import sys
    
    if len(sys.argv) > 1:
        project_path = sys.argv[1]
    else:
        # Use a temporary directory for testing if no path provided
        import tempfile
        project_path = tempfile.mkdtemp(prefix="lineage_test_")
    
    analyzer = TableLineageAnalyzer(project_path)
    results = analyzer.print_lineage_report()
    
    return results


if __name__ == "__main__":
    main()
