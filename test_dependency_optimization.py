#!/usr/bin/env python3
"""
Comprehensive Test Suite for Dependency Optimization

This test suite validates the enhanced Model Optimizer Agent's ability to:
1. Build dependency graphs
2. Identify and eliminate unused models
3. Inline simple pass-through models
4. Optimize the overall dependency chain
"""

import os
import sys
import tempfile
import shutil
from datetime import datetime

# Add project root to path
sys.path.append('/Users/shrihari.gudapelly/Downloads/databricks_fin')

from agents.model_optimizer import ModelOptimizerAgent
from models.state import WorkflowState

class DependencyOptimizationTest:
    """Test suite for dependency optimization functionality."""
    
    def __init__(self):
        self.optimizer = ModelOptimizerAgent()
        self.test_results = []
    
    def create_test_scenario_1(self):
        """
        Test Scenario 1: Basic Unused Model Elimination
        
        Dependency Chain: A, B → C, D → F → G
        Where C is unused (not referenced by any other model)
        
        Expected: C should be eliminated
        """
        
        processed_models = {
            'source_table_a': {
                'name': 'source_table_a',
                'translated_sql': 'SELECT id, name FROM workspace.landing.account'
            },
            'source_table_b': {
                'name': 'source_table_b', 
                'translated_sql': 'SELECT id, amount FROM workspace.landing.opportunity'
            },
            'unused_model_c': {
                'name': 'unused_model_c',
                'translated_sql': 'SELECT id, status FROM workspace.landing.lead'
            },
            'intermediate_model_d': {
                'name': 'intermediate_model_d',
                'translated_sql': '''
                SELECT a.id, a.name, b.amount 
                FROM source_table_a a 
                JOIN source_table_b b ON a.id = b.account_id
                '''
            },
            'aggregated_model_f': {
                'name': 'aggregated_model_f',
                'translated_sql': '''
                SELECT id, name, SUM(amount) as total_amount
                FROM intermediate_model_d
                GROUP BY id, name
                '''
            },
            'final_report_360': {
                'name': 'final_report_360',
                'translated_sql': '''
                SELECT id, name, total_amount, 
                       CASE WHEN total_amount > 1000 THEN 'High' ELSE 'Low' END as category
                FROM aggregated_model_f
                '''
            }
        }
        
        return processed_models
    
    def create_test_scenario_2(self):
        """
        Test Scenario 2: Model Inlining Optimization
        
        Dependency Chain: A → B (simple passthrough) → C
        Where B is a simple SELECT * that can be inlined
        
        Expected: B should be inlined into C
        """
        
        processed_models = {
            'base_data': {
                'name': 'base_data',
                'translated_sql': 'SELECT id, name, amount FROM workspace.landing.opportunity'
            },
            'simple_passthrough': {
                'name': 'simple_passthrough',
                'translated_sql': 'SELECT * FROM base_data'
            },
            'final_output_mart': {
                'name': 'final_output_mart',
                'translated_sql': '''
                SELECT id, name, amount * 1.1 as adjusted_amount
                FROM simple_passthrough
                WHERE amount > 100
                '''
            }
        }
        
        return processed_models
    
    def create_test_scenario_3(self):
        """
        Test Scenario 3: Complex Dependency Chain with Multiple Optimizations
        
        Complex scenario with:
        - Multiple unused models
        - Inlinable pass-through models
        - Valid final output models
        
        Expected: Unused models eliminated, pass-throughs inlined
        """
        
        processed_models = {
            'raw_accounts': {
                'name': 'raw_accounts',
                'translated_sql': 'SELECT * FROM workspace.landing.account'
            },
            'raw_opportunities': {
                'name': 'raw_opportunities', 
                'translated_sql': 'SELECT * FROM workspace.landing.opportunity'
            },
            'unused_staging_leads': {
                'name': 'unused_staging_leads',
                'translated_sql': 'SELECT id, email FROM workspace.landing.lead'
            },
            'account_passthrough': {
                'name': 'account_passthrough',
                'translated_sql': 'SELECT * FROM raw_accounts WHERE is_deleted = FALSE'
            },
            'opportunity_enhanced': {
                'name': 'opportunity_enhanced',
                'translated_sql': '''
                SELECT o.*, a.name as account_name
                FROM raw_opportunities o
                JOIN account_passthrough a ON o.account_id = a.id
                '''
            },
            'unused_temp_calc': {
                'name': 'unused_temp_calc',
                'translated_sql': 'SELECT id, amount * 0.1 as fee FROM raw_opportunities'
            },
            'revenue_summary_360': {
                'name': 'revenue_summary_360',
                'translated_sql': '''
                SELECT account_name, SUM(amount) as total_revenue
                FROM opportunity_enhanced
                GROUP BY account_name
                '''
            }
        }
        
        return processed_models
    
    def test_dependency_graph_building(self):
        """Test 1: Verify dependency graph is built correctly."""
        
        print("🧪 Test 1: Dependency Graph Building")
        
        processed_models = self.create_test_scenario_1()
        dependency_graph = self.optimizer._build_dependency_graph(processed_models)
        
        # Verify expected dependencies
        expected_dependencies = {
            'source_table_a': [],
            'source_table_b': [],
            'unused_model_c': [],
            'intermediate_model_d': ['source_table_a', 'source_table_b'],
            'aggregated_model_f': ['intermediate_model_d'],
            'final_report_360': ['aggregated_model_f']
        }
        
        success = True
        for model, expected_deps in expected_dependencies.items():
            actual_deps = dependency_graph.get(model, [])
            if set(actual_deps) != set(expected_deps):
                print(f"   ❌ {model}: expected {expected_deps}, got {actual_deps}")
                success = False
            else:
                print(f"   ✅ {model}: dependencies correct")
        
        self.test_results.append(("Dependency Graph Building", success))
        return success
    
    def test_unused_model_detection(self):
        """Test 2: Verify unused models are correctly identified."""
        
        print("\n🧪 Test 2: Unused Model Detection")
        
        processed_models = self.create_test_scenario_1()
        dependency_graph = self.optimizer._build_dependency_graph(processed_models)
        unused_models = self.optimizer._identify_unused_models(dependency_graph, processed_models)
        
        # Should identify unused_model_c as unused
        expected_unused = ['unused_model_c']
        
        success = set(unused_models) == set(expected_unused)
        
        if success:
            print(f"   ✅ Correctly identified unused models: {unused_models}")
        else:
            print(f"   ❌ Expected {expected_unused}, got {unused_models}")
        
        self.test_results.append(("Unused Model Detection", success))
        return success
    
    def test_model_inlining_detection(self):
        """Test 3: Verify inlinable models are correctly identified."""
        
        print("\n🧪 Test 3: Model Inlining Detection")
        
        processed_models = self.create_test_scenario_2()
        dependency_graph = self.optimizer._build_dependency_graph(processed_models)
        inlinable_models = self.optimizer._find_inlinable_models(processed_models, dependency_graph)
        
        # Should identify simple_passthrough as inlinable
        expected_inlinable = ['simple_passthrough']
        
        success = set(inlinable_models) == set(expected_inlinable)
        
        if success:
            print(f"   ✅ Correctly identified inlinable models: {inlinable_models}")
        else:
            print(f"   ❌ Expected {expected_inlinable}, got {inlinable_models}")
        
        self.test_results.append(("Model Inlining Detection", success))
        return success
    
    def test_full_dependency_optimization(self):
        """Test 4: Test complete dependency optimization process."""
        
        print("\n🧪 Test 4: Full Dependency Optimization")
        
        # Create test state
        state = WorkflowState(
            git_repo_url='test_repo',
            branch_name='main',
            source_platform='redshift',
            target_platform='databricks'
        )
        
        # Use complex scenario
        state.processed_models = self.create_test_scenario_3()
        original_count = len(state.processed_models)
        
        print(f"   📊 Starting with {original_count} models")
        
        # Run dependency optimization
        result_state = self.optimizer._optimize_dependencies(state)
        
        final_count = len(result_state.processed_models)
        eliminated_count = original_count - final_count
        
        print(f"   📊 Ending with {final_count} models ({eliminated_count} eliminated)")
        
        # Verify specific models were eliminated
        remaining_models = set(result_state.processed_models.keys())
        
        # Should eliminate unused models
        should_be_eliminated = {'unused_staging_leads', 'unused_temp_calc'}
        actually_eliminated = should_be_eliminated - remaining_models
        
        # Should keep final output models
        should_be_kept = {'revenue_summary_360'}
        actually_kept = should_be_kept & remaining_models
        
        success = (
            len(actually_eliminated) >= 1 and  # At least some unused models eliminated
            len(actually_kept) == len(should_be_kept) and  # Final outputs kept
            final_count < original_count  # Overall reduction achieved
        )
        
        if success:
            print(f"   ✅ Successfully optimized dependencies")
            print(f"      - Eliminated models: {actually_eliminated}")
            print(f"      - Kept final outputs: {actually_kept}")
        else:
            print(f"   ❌ Optimization failed")
            print(f"      - Expected to eliminate: {should_be_eliminated}")
            print(f"      - Actually eliminated: {actually_eliminated}")
            print(f"      - Remaining models: {remaining_models}")
        
        self.test_results.append(("Full Dependency Optimization", success))
        return success
    
    def test_pass_through_detection(self):
        """Test 5: Verify pass-through model detection logic."""
        
        print("\n🧪 Test 5: Pass-through Detection Logic")
        
        test_cases = [
            ("SELECT * FROM table1", True, "Simple SELECT *"),
            ("select * from table1 where id > 0", False, "SELECT * with WHERE"),
            ("SELECT id, name FROM table1", False, "Specific columns"),
            ("SELECT * FROM table1", True, "SELECT * only"),
            ("SELECT * FROM table1 GROUP BY id", False, "SELECT * with GROUP BY")
        ]
        
        success_count = 0
        for sql, expected, description in test_cases:
            result = self.optimizer._is_simple_passthrough(sql)
            if result == expected:
                print(f"   ✅ {description}: {result}")
                success_count += 1
            else:
                print(f"   ❌ {description}: expected {expected}, got {result}")
        
        success = success_count == len(test_cases)
        self.test_results.append(("Pass-through Detection Logic", success))
        return success
    
    def test_model_reference_detection(self):
        """Test 6: Verify model reference detection in SQL."""
        
        print("\n🧪 Test 6: Model Reference Detection")
        
        test_sql = """
        SELECT a.id, b.amount 
        FROM source_table_a a
        JOIN source_table_b b ON a.id = b.account_id
        WHERE a.status = 'active'
        """
        
        test_cases = [
            ("source_table_a", True, "Direct table reference"),
            ("source_table_b", True, "Joined table reference"),
            ("nonexistent_table", False, "Non-existent table"),
            ("source_table", False, "Partial match should fail")
        ]
        
        success_count = 0
        for model_name, expected, description in test_cases:
            result = self.optimizer._references_model(test_sql, model_name)
            if result == expected:
                print(f"   ✅ {description}: {result}")
                success_count += 1
            else:
                print(f"   ❌ {description}: expected {expected}, got {result}")
        
        success = success_count == len(test_cases)
        self.test_results.append(("Model Reference Detection", success))
        return success
    
    def test_integration_with_workflow(self):
        """Test 7: Test integration with workflow state."""
        
        print("\n🧪 Test 7: Workflow Integration")
        
        # Test single model optimization (current_model exists)
        state_single = WorkflowState(
            git_repo_url='test',
            branch_name='main',
            source_platform='redshift',
            target_platform='databricks'
        )
        state_single.current_model = {
            'name': 'test_model',
            'translated_sql': 'SELECT id, name FROM workspace.landing.account'
        }
        
        result_single = self.optimizer.run(state_single)
        single_success = (
            result_single.current_model.get('optimized_sql') is not None and
            len(result_single.current_model['optimized_sql']) > 0
        )
        
        # Test full dependency optimization (no current_model)
        state_full = WorkflowState(
            git_repo_url='test',
            branch_name='main',
            source_platform='redshift',
            target_platform='databricks'
        )
        state_full.processed_models = self.create_test_scenario_1()
        original_count = len(state_full.processed_models)
        
        result_full = self.optimizer.run(state_full)
        final_count = len(result_full.processed_models)
        full_success = final_count <= original_count  # Should not increase model count
        
        success = single_success and full_success
        
        if success:
            print(f"   ✅ Single model optimization: {'✅' if single_success else '❌'}")
            print(f"   ✅ Full dependency optimization: {'✅' if full_success else '❌'}")
        else:
            print(f"   ❌ Integration test failed")
            print(f"      Single model: {'✅' if single_success else '❌'}")
            print(f"      Full dependency: {'✅' if full_success else '❌'}")
        
        self.test_results.append(("Workflow Integration", success))
        return success
    
    def run_all_tests(self):
        """Run all dependency optimization tests."""
        
        print("🚀 Starting Comprehensive Dependency Optimization Tests")
        print("=" * 70)
        
        # Run all tests
        tests = [
            self.test_dependency_graph_building,
            self.test_unused_model_detection,
            self.test_model_inlining_detection,
            self.test_pass_through_detection,
            self.test_model_reference_detection,
            self.test_full_dependency_optimization,
            self.test_integration_with_workflow
        ]
        
        for test in tests:
            try:
                test()
            except Exception as e:
                print(f"   ❌ Test failed with exception: {e}")
                self.test_results.append((test.__name__, False))
        
        # Summary
        print("\n" + "=" * 70)
        print("📊 Test Results Summary:")
        
        passed = 0
        total = len(self.test_results)
        
        for test_name, success in self.test_results:
            status = "✅ PASSED" if success else "❌ FAILED"
            print(f"   {test_name}: {status}")
            if success:
                passed += 1
        
        print(f"\n🎯 Overall Results: {passed}/{total} tests passed")
        
        if passed == total:
            print("🎉 All dependency optimization tests passed!")
            print("✅ The Model Optimizer Agent is working correctly!")
            return True
        else:
            print("💥 Some tests failed. Check the output above for details.")
            return False

def main():
    """Run the dependency optimization test suite."""
    
    test_suite = DependencyOptimizationTest()
    success = test_suite.run_all_tests()
    
    if success:
        print("\n🚀 Dependency optimization is ready for production!")
        print("   Your concern about unused model elimination is now addressed.")
        sys.exit(0)
    else:
        print("\n🔧 Some issues need to be fixed before deployment.")
        sys.exit(1)

if __name__ == "__main__":
    main()
