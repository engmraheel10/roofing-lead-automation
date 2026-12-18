<?php
/**
 * Plugin Name: Roofing Lead Automation Connector
 * Description: Lightweight TCPA-compliant roofing quote form and landing page shortcodes that sync leads to FastAPI + PostgreSQL + Google Sheets, with a local WordPress fallback buffer for seamless WP migrations.
 * Version: 1.0.0
 * Author: MoonaStack
 */

if (!defined('ABSPATH')) {
    exit;
}

define('RLA_PLUGIN_DIR', plugin_dir_path(__FILE__));
define('RLA_PLUGIN_URL', plugin_dir_url(__FILE__));

require_once RLA_PLUGIN_DIR . 'includes/class-rla-settings.php';
require_once RLA_PLUGIN_DIR . 'includes/class-rla-buffer.php';
require_once RLA_PLUGIN_DIR . 'includes/class-rla-form.php';

function rla_activate_plugin() {
    RLA_Settings::ensure_defaults();
    RLA_Buffer::create_table();
    if (!wp_next_scheduled('rla_retry_unsynced_leads')) {
        wp_schedule_event(time() + 300, 'hourly', 'rla_retry_unsynced_leads');
    }
}
register_activation_hook(__FILE__, 'rla_activate_plugin');

function rla_deactivate_plugin() {
    wp_clear_scheduled_hook('rla_retry_unsynced_leads');
}
register_deactivation_hook(__FILE__, 'rla_deactivate_plugin');

add_action('rla_retry_unsynced_leads', ['RLA_Buffer', 'retry_pending_leads']);

RLA_Settings::init();
RLA_Form::init();
