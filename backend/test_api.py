#!/usr/bin/env python3
"""
Test script to verify API endpoints are working
"""

import requests
import json

BASE_URL = "http://localhost:8000"

def test_health():
    """Test health endpoint"""
    try:
        response = requests.get(f"{BASE_URL}/api/health", timeout=5)
        print(f"✅ Health Check: {response.status_code} - {response.json()}")
        return True
    except Exception as e:
        print(f"❌ Health Check Failed: {e}")
        return False

def test_docs():
    """Test docs endpoint"""
    try:
        response = requests.get(f"{BASE_URL}/api/docs", timeout=5)
        print(f"✅ API Docs: {response.status_code} - Available")
        return True
    except Exception as e:
        print(f"❌ API Docs Failed: {e}")
        return False

def test_openapi():
    """Test OpenAPI schema"""
    try:
        response = requests.get(f"{BASE_URL}/openapi.json", timeout=5)
        schema = response.json()
        endpoints = len(schema.get('paths', {}))
        print(f"✅ OpenAPI Schema: {response.status_code} - {endpoints} endpoints defined")
        return True
    except Exception as e:
        print(f"❌ OpenAPI Schema Failed: {e}")
        return False

def main():
    print("Testing ACCERT-Plus Backend API")
    print("=" * 40)
    
    tests = [
        ("Health Check", test_health),
        ("API Documentation", test_docs), 
        ("OpenAPI Schema", test_openapi)
    ]
    
    passed = 0
    total = len(tests)
    
    for name, test_func in tests:
        print(f"\nTesting {name}...")
        if test_func():
            passed += 1
    
    print("\n" + "=" * 40)
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Backend is working correctly.")
        print(f"\n🌐 Access the API documentation at: {BASE_URL}/api/docs")
        print(f"🔗 You can now use the frontend pages with backend integration")
    else:
        print("⚠️  Some tests failed. Check if the backend server is running:")
        print("   uvicorn api_server:app --reload --host 127.0.0.1 --port 8000")

if __name__ == "__main__":
    main()