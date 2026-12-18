<?php
if (!defined('ABSPATH')) {
    exit;
}

class RLA_Settings {
    const OPTION_KEY = 'rla_settings';

    public static function defaults() {
        return [
            'business_name'   => 'Lone Star Roofing',
            'phone'           => '(512) 555-0199',
            'service_area'    => 'Austin & Dallas, TX',
            'api_base_url'    => 'http://backend:8200',
            'demo_inspector'  => 'http://localhost:8200/demo',
            'tenant_slug'     => 'lone-star-roofing',
            'api_key'         => 'lonestar-demo-key',
            'show_demo_bar'   => '1',
        ];
    }

    public static function ensure_defaults() {
        $existing = get_option(self::OPTION_KEY, []);
        update_option(self::OPTION_KEY, wp_parse_args($existing, self::defaults()));
    }

    public static function get($key = null) {
        $opts = wp_parse_args(get_option(self::OPTION_KEY, []), self::defaults());
        if ($key === null) {
            return $opts;
        }
        return isset($opts[$key]) ? $opts[$key] : '';
    }

    public static function init() {
        add_action('admin_menu', [__CLASS__, 'add_menu']);
        add_action('admin_init', [__CLASS__, 'register_settings']);
    }

    public static function add_menu() {
        add_options_page(
            'Roofing Lead Automation',
            'Roofing Lead Automation',
            'manage_options',
            'roofing-lead-automation',
            [__CLASS__, 'render_page']
        );
    }

    public static function register_settings() {
        register_setting('rla_settings_group', self::OPTION_KEY, [__CLASS__, 'sanitize']);
    }

    public static function sanitize($input) {
        $defaults = self::defaults();
        return [
            'business_name'  => sanitize_text_field($input['business_name'] ?? $defaults['business_name']),
            'phone'          => sanitize_text_field($input['phone'] ?? $defaults['phone']),
            'service_area'   => sanitize_text_field($input['service_area'] ?? $defaults['service_area']),
            'api_base_url'   => esc_url_raw(untrailingslashit($input['api_base_url'] ?? $defaults['api_base_url'])),
            'demo_inspector' => esc_url_raw($input['demo_inspector'] ?? ''),
            'tenant_slug'    => sanitize_key($input['tenant_slug'] ?? $defaults['tenant_slug']),
            'api_key'        => sanitize_text_field($input['api_key'] ?? $defaults['api_key']),
            'show_demo_bar'  => !empty($input['show_demo_bar']) ? '1' : '0',
        ];
    }

    public static function render_page() {
        $opts = self::get();
        $recent = RLA_Buffer::recent_leads(10);
        ?>
        <div class="wrap">
            <h1>Roofing Lead Automation — Client &amp; Backend Settings</h1>
            <p>After migrating this WordPress site to a client's domain (via All-in-One WP Migration), update the client branding and point <strong>FastAPI Backend URL</strong> to your hosted automation server.</p>
            <form method="post" action="options.php">
                <?php settings_fields('rla_settings_group'); ?>
                <table class="form-table" role="presentation">
                    <tr>
                        <th><label for="rla_business_name">Business Name</label></th>
                        <td><input id="rla_business_name" name="<?php echo esc_attr(self::OPTION_KEY); ?>[business_name]" type="text" class="regular-text" value="<?php echo esc_attr($opts['business_name']); ?>" /></td>
                    </tr>
                    <tr>
                        <th><label for="rla_phone">Business Phone</label></th>
                        <td><input id="rla_phone" name="<?php echo esc_attr(self::OPTION_KEY); ?>[phone]" type="text" class="regular-text" value="<?php echo esc_attr($opts['phone']); ?>" /></td>
                    </tr>
                    <tr>
                        <th><label for="rla_service_area">Service Area</label></th>
                        <td><input id="rla_service_area" name="<?php echo esc_attr(self::OPTION_KEY); ?>[service_area]" type="text" class="regular-text" value="<?php echo esc_attr($opts['service_area']); ?>" /></td>
                    </tr>
                    <tr>
                        <th><label for="rla_api_base_url">FastAPI Backend URL</label></th>
                        <td>
                            <input id="rla_api_base_url" name="<?php echo esc_attr(self::OPTION_KEY); ?>[api_base_url]" type="url" class="regular-text" value="<?php echo esc_attr($opts['api_base_url']); ?>" />
                            <p class="description">Local Docker default: <code>http://backend:8200</code>. Production example: <code>https://api.yourdomain.com</code>.</p>
                        </td>
                    </tr>
                    <tr>
                        <th><label for="rla_tenant_slug">Tenant Slug</label></th>
                        <td><input id="rla_tenant_slug" name="<?php echo esc_attr(self::OPTION_KEY); ?>[tenant_slug]" type="text" class="regular-text" value="<?php echo esc_attr($opts['tenant_slug']); ?>" /></td>
                    </tr>
                    <tr>
                        <th><label for="rla_demo_inspector">Demo Inspector URL (Optional)</label></th>
                        <td><input id="rla_demo_inspector" name="<?php echo esc_attr(self::OPTION_KEY); ?>[demo_inspector]" type="url" class="regular-text" value="<?php echo esc_attr($opts['demo_inspector']); ?>" /></td>
                    </tr>
                    <tr>
                        <th>Show Sales Demo Banner</th>
                        <td>
                            <label>
                                <input type="checkbox" name="<?php echo esc_attr(self::OPTION_KEY); ?>[show_demo_bar]" value="1" <?php checked($opts['show_demo_bar'], '1'); ?> />
                                Display top demo bar (uncheck when deploying for a paying contractor)
                            </label>
                        </td>
                    </tr>
                </table>
                <?php submit_button('Save Automation Settings'); ?>
            </form>

            <hr />
            <h2>Local Fail-Safe Lead Buffer (Last 10 Submissions)</h2>
            <p>Every submission is stored in WordPress first and forwarded to FastAPI + PostgreSQL + Google Sheets. If the external server is ever unreachable, WP-Cron retries automatically.</p>
            <table class="widefat striped">
                <thead>
                    <tr>
                        <th>ID</th>
                        <th>Submitted</th>
                        <th>Homeowner</th>
                        <th>Job &amp; ZIP</th>
                        <th>Sync Status</th>
                        <th>Remote Lead ID</th>
                    </tr>
                </thead>
                <tbody>
                    <?php if (empty($recent)) : ?>
                        <tr><td colspan="6">No WordPress submissions yet.</td></tr>
                    <?php else : ?>
                        <?php foreach ($recent as $row) : ?>
                            <tr>
                                <td><?php echo esc_html($row->id); ?></td>
                                <td><?php echo esc_html($row->created_at); ?></td>
                                <td><?php echo esc_html($row->full_name . ' (' . $row->phone . ')'); ?></td>
                                <td><?php echo esc_html($row->job_type . ' · ' . $row->zip_code); ?></td>
                                <td><strong><?php echo esc_html($row->sync_status); ?></strong></td>
                                <td><code><?php echo esc_html($row->remote_lead_id ?: '—'); ?></code></td>
                            </tr>
                        <?php endforeach; ?>
                    <?php endif; ?>
                </tbody>
            </table>
        </div>
        <?php
    }
}
