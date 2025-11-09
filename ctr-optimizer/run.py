"""
CTR Optimizer - Main Application Entry Point
NO OAUTH - CSV UPLOAD ONLY
"""

from app import create_app
import os

# Create app
app = create_app(os.getenv('FLASK_ENV', 'development'))

if __name__ == '__main__':
    print("""
    ╔════════════════════════════════════════════════════════════╗
    ║      🎯 CTR OPTIMIZATION ASSISTANT - Starting...          ║
    ║                                                            ║
    ║  🚀 Server: http://localhost:5000                         ║
    ║  📝 Upload CSV and get AI-powered recommendations         ║
    ║                                                            ║
    ╚════════════════════════════════════════════════════════════╝
    """)

    app.run(host='0.0.0.0', port=5000, debug=True)
