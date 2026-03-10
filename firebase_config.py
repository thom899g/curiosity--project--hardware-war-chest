"""
Firebase Admin SDK initialization with proper error handling and environment validation.
Architectural Rationale: Firebase Firestore provides real-time event sourcing with automatic
scalability and built-in security rules, eliminating database administration overhead.
"""
import os
import json
import logging
from typing import Optional
from pathlib import Path

import firebase_admin
from firebase_admin import credentials, firestore, exceptions
from google.cloud.firestore_v1.base_client import BaseClient

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class FirebaseConfigError(Exception):
    """Custom exception for Firebase configuration failures"""
    pass

class FirestoreClient:
    """Singleton Firestore client with connection pooling and health checks"""
    
    _instance: Optional['FirestoreClient'] = None
    _client: Optional[BaseClient] = None
    
    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(FirestoreClient, cls).__new__(cls)
            cls._instance._initialize()
        return cls._instance
    
    def _initialize(self):
        """Initialize Firebase Admin SDK with robust error handling"""
        try:
            # Priority 1: Check for service account JSON in environment variable
            if os.environ.get('FIREBASE_SERVICE_ACCOUNT_JSON'):
                service_account_info = json.loads(os.environ['FIREBASE_SERVICE_ACCOUNT_JSON'])
                cred = credentials.Certificate(service_account_info)
            
            # Priority 2: Check for service account file
            elif os.path.exists('service-account.json'):
                cred = credentials.Certificate('service-account.json')
            
            # Priority 3: Use default application credentials (for Cloud Run/App Engine)
            else:
                cred = credentials.ApplicationDefault()
                logger.info("Using application default credentials")
            
            # Initialize Firebase app if not already initialized
            if not firebase_admin._apps:
                firebase_admin.initialize_app(cred)
            
            # Create Firestore client with explicit settings
            self._client = firestore.client()
            
            # Test connection
            test_doc = self._client.collection('connection_test').document('ping')
            test_doc.set({'timestamp': firestore.SERVER_TIMESTAMP, 'status': 'healthy'})
            test_doc.delete()  # Clean up test document
            
            logger.info("✅ Firestore client initialized successfully")
            
        except json.JSONDecodeError as e:
            raise FirebaseConfigError(f"Invalid service account JSON: {e}")
        except FileNotFoundError:
            raise FirebaseConfigError("Service account file not found and no env var set")
        except exceptions.FirebaseError as e:
            raise FirebaseConfigError(f"Firebase initialization failed: {e}")
        except Exception as e:
            raise FirebaseConfigError(f"Unexpected initialization error: {e}")
    
    @property
    def client(self) -> BaseClient:
        """Get Firestore client with lazy initialization"""
        if self._client is None:
            self._initialize()
        return self._client
    
    def health_check(self) -> bool:
        """Perform health check on Firestore connection"""
        try:
            # Attempt a simple read operation
            self.client.collection('system_health').limit(1).get()
            return True
        except Exception as e:
            logger.error(f"Firestore health check failed: {e}")
            return False

# Global client instance
firestore_client = FirestoreClient()