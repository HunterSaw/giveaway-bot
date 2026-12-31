#!/bin/bash
# Railway Deployment Script
# Usage: ./deploy_railway.sh

echo "🚀 Railway Deployment Helper"
echo "=============================="
echo ""
echo "This script helps you deploy to Railway.app"
echo ""

# Check if git is initialized
if [ ! -d ".git" ]; then
    echo "📁 Initializing Git repository..."
    git init
    git add .
    git commit -m "Initial commit: Giveaway Bot"
    echo "✅ Git initialized"
else
    echo "✅ Git already initialized"
fi

echo ""
echo "📋 Next steps:"
echo ""
echo "1. Create a GitHub repository:"
echo "   - Go to https://github.com/new"
echo "   - Name it (e.g., giveaway-bot)"
echo "   - Don't initialize with README (we have one)"
echo ""
echo "2. Push to GitHub:"
echo "   git remote add origin https://github.com/YOUR_USERNAME/giveaway-bot.git"
echo "   git branch -M main"
echo "   git push -u origin main"
echo ""
echo "3. Deploy on Railway:"
echo "   - Go to https://railway.app"
echo "   - Sign up with GitHub"
echo "   - Click 'New Project' → 'Deploy from GitHub repo'"
echo "   - Select your repository"
echo "   - Railway will auto-detect Python and use nixpacks.toml"
echo ""
echo "4. Set Environment Variables in Railway:"
echo "   - Go to your project → Variables tab"
echo "   - Add these variables:"
echo "     BOT_TOKEN=your_bot_token_from_botfather"
echo "     ADMIN_IDS=your_telegram_user_id"
echo "     BOT_USERNAME=your_bot_username_without_@"
echo "     DATABASE_PATH=giveaway_bot.db"
echo ""
echo "5. Deploy! 🎉"
echo "   - Railway will build and deploy automatically"
echo "   - Check logs in Railway dashboard"
echo ""
echo "💡 Tips:"
echo "   - Railway gives $5 free credit/month (enough for small bot)"
echo "   - Bot will run 24/7 automatically"
echo "   - Logs available in Railway dashboard"
echo "   - Auto-deploys on git push"
echo ""
echo "🔗 Useful links:"
echo "   - Railway docs: https://docs.railway.app"
echo "   - Nixpacks: https://nixpacks.com"
echo ""
echo "Done! 🎁"