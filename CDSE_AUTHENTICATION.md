# Copernicus Data Space Ecosystem (CDSE) Authentication Guide

This guide explains how to set up and use the Copernicus Data Space Ecosystem for automated data acquisition.

## Quick Start

CDSE uses simple email/password authentication - much simpler than Google Earth Engine!

### Step 1: Create Your Account

1. Visit: https://dataspace.copernicus.eu/
2. Click "Sign In" or "Register"
3. Create a free account with your email and password
4. Verify your email if required

### Step 2: Set Your Credentials

**Windows PowerShell:**
```powershell
$env:CDSE_EMAIL="your-email@example.com"
$env:CDSE_PASSWORD="your-password"
```

**Windows CMD:**
```cmd
set CDSE_EMAIL=your-email@example.com
set CDSE_PASSWORD=your-password
```

**Linux/Mac:**
```bash
export CDSE_EMAIL="your-email@example.com"
export CDSE_PASSWORD="your-password"
```

**Or add to your `.env` file:**
```
CDSE_EMAIL=your-email@example.com
CDSE_PASSWORD=your-password
```

### Step 3: Verify It Works

Test the credentials:
```powershell
curl http://localhost:8000/api/health
```

You should see `"cdse": true` in the response.

## Why CDSE is Better

✅ **No complex project registration**  
✅ **No gcloud installation needed**  
✅ **Simple email/password authentication**  
✅ **Free access to Sentinel-2 data**  
✅ **Official ESA service**  
✅ **Works on Windows, Linux, Mac**  
✅ **Automatic token refresh**  

## Account Management

### Creating Your Account

1. **Sign up**: https://dataspace.copernicus.eu/
2. **Verify** your email address
3. **Login** with your email and password
4. **That's it!** No API keys needed

### Security Best Practices

- **Never commit passwords to git**
- **Use environment variables** for local development
- **Use secrets management** for production (e.g., Azure Key Vault, AWS Secrets Manager)
- **Use strong passwords**
- **Enable 2FA if available** on your CDSE account

## Troubleshooting

### Error: "CDSE email and password required"

**Solution:** Set both environment variables:
```powershell
$env:CDSE_EMAIL="your-email@example.com"
$env:CDSE_PASSWORD="your-password"
```

### Error: "CDSE authentication failed" or "401 Unauthorized"

**Solution:**
1. Verify your email and password are correct
2. Check that your account is active and verified
3. Try logging in at https://dataspace.copernicus.eu/ to verify credentials
4. Ensure your account hasn't been locked or suspended

### Error: "API rate limit exceeded"

**Solution:**
- CDSE has rate limits on free accounts
- Wait a few minutes and try again
- Consider upgrading to a paid plan for higher limits

### Error: "No images found"

**Solution:**
- Check your date range (images must exist for that period)
- Increase `max_cloud_cover` value
- Verify your AOI coordinates are correct

## Environment Variables

You can set these environment variables:

- `CDSE_EMAIL`: Your CDSE account email (required)
- `CDSE_PASSWORD`: Your CDSE account password (required)
- `CDSE_MAX_CLOUD_COVER`: Maximum cloud cover percentage (default: 20.0)
- `CDSE_DEM_SOURCE`: DEM source - "SRTM" or "AW3D30" (default: "SRTM")

## Next Steps

Once your API key is set, you can use automated data acquisition:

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

The system will automatically download Sentinel-2 imagery and DEM data from CDSE!

## Support

- **CDSE Documentation**: https://documentation.dataspace.copernicus.eu/
- **CDSE Website**: https://dataspace.copernicus.eu/
- **Support**: Check CDSE support channels for API issues

