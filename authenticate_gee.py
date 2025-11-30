#!/usr/bin/env python3
"""
Helper script to authenticate with Google Earth Engine.
This script helps set up authentication for Windows users.
"""

import os
import sys

try:
    import ee
except ImportError:
    print("ERROR: earthengine-api is not installed.")
    print("Please install it with: pip install earthengine-api")
    sys.exit(1)

def authenticate_with_service_account():
    """Authenticate using service account credentials."""
    credentials_path = os.getenv('EE_CREDENTIALS_PATH')
    
    if not credentials_path:
        print("\n" + "="*60)
        print("SERVICE ACCOUNT AUTHENTICATION")
        print("="*60)
        print("\nTo use service account authentication:")
        print("1. Create a service account in Google Cloud Console")
        print("2. Enable Earth Engine API")
        print("3. Download the JSON key file")
        print("4. Set environment variable:")
        print("   $env:EE_CREDENTIALS_PATH=\"C:\\path\\to\\credentials.json\"")
        print("\nSee GEE_AUTHENTICATION.md for detailed instructions.")
        return False
    
    if not os.path.exists(credentials_path):
        print(f"\nERROR: Credentials file not found: {credentials_path}")
        return False
    
    try:
        import json
        with open(credentials_path, 'r') as f:
            creds_data = json.load(f)
            service_account = creds_data.get('client_email')
        
        if service_account:
            print(f"\nUsing service account: {service_account}")
        
        os.environ['GOOGLE_APPLICATION_CREDENTIALS'] = os.path.abspath(credentials_path)
        
        project_id = os.getenv('EE_PROJECT_ID')
        if project_id:
            ee.Initialize(project=project_id)
        else:
            ee.Initialize()
        print("Successfully authenticated with service account!")
        return True
    except Exception as e:
        print(f"\nERROR: Failed to authenticate with service account: {e}")
        print("\nMake sure:")
        print("1. The service account is registered in Earth Engine Code Editor")
        print("2. The JSON file is valid")
        print("3. Earth Engine API is enabled for your project")
        return False

def authenticate_with_browser():
    """Authenticate using browser OAuth flow (no gcloud needed)."""
    print("\n" + "="*60)
    print("BROWSER AUTHENTICATION")
    print("="*60)
    print("\nThis will open a browser for you to sign in with your Google account.")
    print("No gcloud CLI required!")
    print()
    
    try:
        # Use 'localhost' auth_mode to skip gcloud and use browser OAuth flow
        print("Opening browser for authentication...")
        ee.Authenticate(auth_mode='localhost')
        
        project_id = os.getenv('EE_PROJECT_ID', 'eduai-468018')
        
        # Try to initialize with project ID first (if provided)
        try:
            print(f"\nInitializing Earth Engine with project: {project_id}...")
            ee.Initialize(project=project_id)
            print(f"Successfully authenticated with project: {project_id}!")
        except Exception as init_error:
            error_msg = str(init_error).lower()
            
            # Check for specific error types
            if 'not signed up' in error_msg or 'not registered' in error_msg:
                raise RuntimeError(
                    "Earth Engine account not fully registered.\n\n"
                    "SOLUTION:\n"
                    "1. Visit https://code.earthengine.google.com/\n"
                    "2. Sign in with your Google account\n"
                    "3. Complete the Earth Engine registration/signup process\n"
                    "4. Accept the terms of service\n"
                    "5. Then run this script again\n\n"
                    "Earth Engine requires account registration before use."
                ) from init_error
            elif 'permission' in error_msg or 'serviceusage' in error_msg:
                # Project permission error - try without project ID as fallback
                print(f"\nWarning: Permission denied for project '{project_id}'.")
                print("Trying without project ID (works for free accounts)...")
                try:
                    ee.Initialize()  # Try without project ID
                    print("Successfully authenticated without project ID!")
                    print("(Using Earth Engine without project ID - works for free accounts)")
                except Exception as fallback_error:
                    raise RuntimeError(
                        f"Permission denied for project '{project_id}' and initialization without project also failed.\n\n"
                        "SOLUTIONS:\n"
                        "1. Make sure you have access to the project in Google Cloud Console\n"
                        "2. Enable Earth Engine API for your project\n"
                        "3. Or unset the project ID: $env:EE_PROJECT_ID=$null\n"
                        f"Original error: {init_error}"
                    ) from fallback_error
            elif 'credentials' in error_msg or 'authenticate' in error_msg:
                raise RuntimeError(
                    "Authentication issue. Try re-authenticating:\n"
                    "  python -c \"import ee; ee.Authenticate(auth_mode='localhost'); ee.Initialize()\""
                ) from init_error
            else:
                # Generic error
                raise RuntimeError(f"Failed to initialize: {init_error}") from init_error
        
        print("Your credentials have been saved for future use.")
        return True
    except Exception as e:
        error_msg = str(e).lower()
        if 'gcloud' in error_msg:
            # Fallback: try without specifying auth_mode
            try:
                print("\nTrying alternative authentication method...")
                ee.Authenticate()
                project_id = os.getenv('EE_PROJECT_ID', 'eduai-468018')
                ee.Initialize(project=project_id)
                print("\n✓ Successfully authenticated!")
                return True
            except Exception as e2:
                print(f"\nERROR: Authentication failed: {e2}")
                print("\nIf you see 'gcloud not found', you can:")
                print("1. Use Service Account (no gcloud needed):")
                print("   Set EE_CREDENTIALS_PATH environment variable")
                print("2. Install gcloud CLI: https://cloud.google.com/sdk/docs/install")
                return False
        else:
            print(f"\nERROR: Authentication failed: {e}")
            return False

def main():
    """Main authentication flow."""
    print("="*60)
    print("Google Earth Engine Authentication Helper")
    print("="*60)
    
    # Check if already authenticated
    try:
        project_id = os.getenv('EE_PROJECT_ID', 'car-pooling-dc7a3')
        ee.Initialize(project=project_id)
        print("\nAlready authenticated! You're good to go.")
        return 0
    except Exception:
        pass  # Not authenticated, continue
    
    # Try browser authentication first (easiest, works with free account)
    if authenticate_with_browser():
        return 0
    
    # Try service account if browser auth failed and credentials are set
    if os.getenv('EE_CREDENTIALS_PATH'):
        if authenticate_with_service_account():
            return 0
    
    # If both failed, provide instructions
    print("\n" + "="*60)
    print("AUTHENTICATION SETUP REQUIRED")
    print("="*60)
    print("\nBrowser authentication should work with your free Google account.")
    print("If it failed, try these troubleshooting steps:")
    print("\n1. Make sure you have a Google account with Earth Engine access")
    print("   - Visit: https://code.earthengine.google.com/")
    print("   - Sign in and complete registration if needed")
    print("\n2. Try running manually:")
    print("   python -c \"import ee; ee.Authenticate(auth_mode='localhost'); ee.Initialize()\"")
    print("\n3. ALTERNATIVE: Service Account (For production/automation):")
    print("   - See GEE_AUTHENTICATION.md for service account setup")
    print("   - Set EE_CREDENTIALS_PATH environment variable")
    print("\nFor detailed instructions, see GEE_AUTHENTICATION.md")
    
    return 1

if __name__ == '__main__':
    sys.exit(main())

