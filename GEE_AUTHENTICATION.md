# Google Earth Engine (GEE) Authentication Guide

This guide explains how to set up Google Earth Engine authentication for the Illegal Mining Detection System.

## Quick Start - Browser Authentication (Easiest - Works on All Platforms!)

This method uses your free Google account and opens a browser for authentication. **No gcloud CLI needed!**

### Step 1: Run the Authentication Helper

**Windows/Linux/Mac:**
```powershell
python authenticate_gee.py
```

Or manually:
```python
python -c "import ee; ee.Authenticate(auth_mode='localhost'); ee.Initialize()"
```

### Step 2: Complete Authentication in Browser

1. A browser window will automatically open
2. Sign in with your **free Google account**
3. Grant Earth Engine access when prompted
4. You'll see an authorization code
5. Copy and paste it back into the terminal when prompted

### Step 3: Done!

Your credentials are saved automatically. You only need to do this once!

**That's it!** No service accounts, no gcloud CLI, no complex setup needed.

**Note:** For free Google accounts, Earth Engine works without a project ID. If you see a "permission" error about a project, the system will automatically try without a project ID.

### Step 1: Use the Helper Script (Easiest)

Run the authentication helper:
```powershell
python authenticate_gee.py
```

This script will:
- Check if you're already authenticated
- Open a browser for you to sign in with your Google account
- Guide you through the authentication process
- Save credentials automatically

### Step 2: Manual Browser Authentication

**Direct command (no gcloud needed):**
```powershell
python -c "import ee; ee.Authenticate(auth_mode='localhost'); ee.Initialize()"
```

This will:
1. Open your browser automatically
2. Ask you to sign in with your Google account
3. Show you an authorization code
4. You paste the code back into the terminal
5. Credentials are saved for future use

### Step 2: Complete Authentication

1. A browser window will automatically open
2. Sign in with your Google account
3. Grant Earth Engine access when prompted
4. Copy the authorization code if shown
5. Paste it back into the terminal if requested

### Step 3: Set Project ID (Optional)

**Windows PowerShell:**
```powershell
$env:EE_PROJECT_ID="your-project-id"
```

**Windows CMD:**
```cmd
set EE_PROJECT_ID=your-project-id
```

**Linux/Mac:**
```bash
export EE_PROJECT_ID="your-project-id"
```

**Or add to your `.env` file:**
```
EE_PROJECT_ID=your-project-id
```

**Note:** If you don't set a project ID, it will use the default: `car-pooling-dc7a3`

### Step 4: Verify It Works

Test the credentials:
```powershell
curl http://localhost:8000/api/health
```

You should see `"gee": true` in the response.

### That's It!

The credentials are saved automatically and will be reused for future sessions. You only need to authenticate once!

## Service Account Method (Works Without gcloud - Best for Windows)

This method doesn't require gcloud CLI and works perfectly on Windows. It's also better for production/automated environments.

If you need service account authentication for automated/production environments:

### Step 1: Create a Google Cloud Project

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project or select an existing one
3. Note your **Project ID** (e.g., `my-project-123456`)

### Step 2: Enable Earth Engine API

1. In Google Cloud Console, go to **APIs & Services** > **Library**
2. Search for "Earth Engine API"
3. Click **Enable**

### Step 3: Create a Service Account

1. Go to **IAM & Admin** > **Service Accounts**
2. Click **Create Service Account**
3. Enter a name (e.g., `earth-engine-service`)
4. Click **Create and Continue**
5. Grant role: **Earth Engine User** (or **Editor** for full access)
6. Click **Continue** then **Done**

### Step 4: Create and Download Service Account Key

1. Click on the service account you just created
2. Go to **Keys** tab
3. Click **Add Key** > **Create new key**
4. Select **JSON** format
5. Click **Create** - this downloads a JSON file
6. **Save this file securely** (e.g., `C:\Users\YourName\gee-credentials.json`)

### Step 5: Register Service Account with Earth Engine

1. Go to [Earth Engine Code Editor](https://code.earthengine.google.com/)
2. Click on your profile icon > **Settings**
3. Scroll to **Service Accounts**
4. Click **Register Service Account**
5. Enter your service account email (from Step 3)
6. Click **Register**

### Step 6: Set Environment Variables

**Windows PowerShell:**
```powershell
$env:EE_CREDENTIALS_PATH="C:\Users\YourName\gee-credentials.json"
$env:EE_SERVICE_ACCOUNT="your-service-account@your-project.iam.gserviceaccount.com"
$env:EE_PROJECT_ID="your-project-id"
```

**Windows CMD:**
```cmd
set EE_CREDENTIALS_PATH=C:\Users\YourName\gee-credentials.json
set EE_SERVICE_ACCOUNT=your-service-account@your-project.iam.gserviceaccount.com
set EE_PROJECT_ID=your-project-id
```

**Linux/Mac:**
```bash
export EE_CREDENTIALS_PATH="/path/to/gee-credentials.json"
export EE_SERVICE_ACCOUNT="your-service-account@your-project.iam.gserviceaccount.com"
export EE_PROJECT_ID="your-project-id"
```

## Why Browser Authentication is Better

✅ **No setup required** - just run one command  
✅ **No service account creation needed**  
✅ **Works on Windows, Linux, Mac**  
✅ **Uses your existing Google account**  
✅ **Credentials saved automatically**  
✅ **Perfect for development and testing**

## Troubleshooting

### Error: "No credentials found"

**Solution:** Run the browser authentication command:
```powershell
python -c "import ee; ee.Authenticate(); ee.Initialize()"
```

### Error: Browser doesn't open

**Solution:** 
1. Check if you have a default browser set
2. Try running the command in a different terminal
3. Manually visit the URL shown in the terminal output

### Error: "Permission denied" or "Access denied"

**Solution:** 
1. Make sure you signed in with a Google account that has Earth Engine access
2. Visit [Earth Engine Code Editor](https://code.earthengine.google.com/) and sign in
3. If you see a sign-up page, complete the Earth Engine registration

### Error: "Failed to initialize Google Earth Engine"

**Solution:**
1. Verify you completed the authentication flow
2. Check that credentials were saved (usually in `~/.config/earthengine/` on Linux/Mac or `%USERPROFILE%\.config\earthengine\` on Windows)
3. Try re-authenticating:
   ```powershell
   python -c "import ee; ee.Authenticate(); ee.Initialize()"
   ```

### Error: "Project not found" or "Permission denied" for project

**Solution:**
1. **For free accounts (Recommended):** Unset the project ID and use Earth Engine without it:
   ```powershell
   $env:EE_PROJECT_ID=$null  # PowerShell
   unset EE_PROJECT_ID  # Linux/Mac
   ```
   Free accounts can use Earth Engine without a project ID.

2. **Or create your own project:**
   - Create a project in Google Cloud Console
   - Enable Earth Engine API
   - Set: `$env:EE_PROJECT_ID="your-project-id"`

### Error: "Caller does not have required permission to use project"

**Solution:**
This means you don't have access to the specified project. For free accounts:
1. Unset the project ID:
   ```powershell
   $env:EE_PROJECT_ID=$null  # PowerShell
   ```
2. The system will automatically use Earth Engine without a project ID
3. Or create your own Google Cloud project and use that project ID

## Environment Variables

You can set these environment variables:

- `EE_PROJECT_ID`: Google Cloud project ID (optional - free accounts can work without it)
- `EE_CREDENTIALS_PATH`: Path to service account JSON key file (only for service account auth)
- `EE_SERVICE_ACCOUNT`: Service account email address (only for service account auth)

**Note:** For free Google accounts using browser authentication, you don't need a project ID. The system will work without it.

## Security Best Practices

- **Browser authentication credentials** are stored locally in your user directory
- **Never commit credentials to git** - Add credential directories to `.gitignore`
- **Use service accounts** for production/automated environments
- **Rotate service account keys** regularly if using service accounts
- **Limit service account permissions** to only what's needed

## Next Steps

Once your credentials are set, you can use automated data acquisition:

```json
{
  "auto_download": true,
  "start_date": "2024-01-01",
  "end_date": "2024-12-31",
  "aoi": {"geojson": {...}},
  "lease_file_id": "...",
  "max_cloud_cover": 20.0,
  "dem_source": "SRTM"
}
```

The system will automatically download Sentinel-2 imagery and DEM data from Google Earth Engine!

## Support

- **Earth Engine Documentation**: https://developers.google.com/earth-engine
- **Python API Guide**: https://developers.google.com/earth-engine/guides/python_install
- **Earth Engine Code Editor**: https://code.earthengine.google.com/
