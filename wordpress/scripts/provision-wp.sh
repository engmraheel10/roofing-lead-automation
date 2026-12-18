#!/usr/bin/env bash
set -euo pipefail

echo "[wp-provision] Waiting for WordPress core files and database..."
for i in $(seq 1 60); do
  if wp db check --allow-root >/dev/null 2>&1; then
    break
  fi
  sleep 2
done

WP_URL="${WP_SITE_URL:-http://localhost:8280}"
WP_TITLE="${WP_SITE_TITLE:-Lone Star Roofing}"
WP_ADMIN_USER="${WP_ADMIN_USER:-admin}"
WP_ADMIN_PASS="${WP_ADMIN_PASS:-RoofingDemo2026!}"
WP_ADMIN_EMAIL="${WP_ADMIN_EMAIL:-admin@lonestarroofing-demo.example}"

if ! wp core is-installed --allow-root >/dev/null 2>&1; then
  echo "[wp-provision] Installing WordPress at ${WP_URL}..."
  wp core install \
    --url="${WP_URL}" \
    --title="${WP_TITLE}" \
    --admin_user="${WP_ADMIN_USER}" \
    --admin_password="${WP_ADMIN_PASS}" \
    --admin_email="${WP_ADMIN_EMAIL}" \
    --skip-email \
    --allow-root
else
  echo "[wp-provision] WordPress already installed."
fi

echo "[wp-provision] Activating theme and Roofing Lead Automation plugin..."
wp theme activate lonestar-roofing --allow-root
wp plugin activate roofing-lead-automation --allow-root

echo "[wp-provision] Configuring permalinks and .htaccess..."
cat > /var/www/html/.htaccess <<'EOF'
# BEGIN WordPress
<IfModule mod_rewrite.c>
RewriteEngine On
RewriteRule .* - [E=HTTP_AUTHORIZATION:%{HTTP:Authorization}]
RewriteBase /
RewriteRule ^index\.php$ - [L]
RewriteCond %{REQUEST_FILENAME} !-f
RewriteCond %{REQUEST_FILENAME} !-d
RewriteRule . /index.php [L]
</IfModule>
# END WordPress
EOF
wp rewrite structure '/%postname%/' --allow-root
wp rewrite flush --allow-root

# Create Privacy Policy page if missing
if ! wp post list --post_type=page --name=privacy-policy --field=ID --allow-root | grep -q '[0-9]'; then
  wp post create --post_type=page --post_status=publish --post_name=privacy-policy \
    --post_title="Privacy Policy" \
    --post_content="<p>No mobile information will be shared with third parties/affiliates for marketing/promotional purposes. Text messaging originator opt-in data and consent will not be shared with any third parties. Reply STOP to opt out, HELP for help.</p>" \
    --allow-root
fi

# Create Terms of Service page if missing
if ! wp post list --post_type=page --name=terms-of-service --field=ID --allow-root | grep -q '[0-9]'; then
  wp post create --post_type=page --post_status=publish --post_name=terms-of-service \
    --post_title="Terms of Service" \
    --post_content="<p>Lone Star Roofing Quote &amp; Appointment Alerts: Msg frequency varies (1-3 msgs/request). Msg &amp; data rates may apply. Reply STOP to cancel, HELP for help. Carriers are not liable for delayed or undelivered messages.</p>" \
    --allow-root
fi

# Install All-in-One WP Migration for 1-click transfer to another WordPress host
if ! wp plugin is-installed all-in-one-wp-migration --allow-root >/dev/null 2>&1; then
  echo "[wp-provision] Installing All-in-One WP Migration plugin..."
  wp plugin install all-in-one-wp-migration --activate --allow-root || echo "[wp-provision] Warning: could not download all-in-one-wp-migration (offline?)."
else
  wp plugin activate all-in-one-wp-migration --allow-root || true
fi

echo "[wp-provision] WordPress provisioning complete!"
