<?php
if (!defined('ABSPATH')) {
    exit;
}

class RLA_Buffer {
    public static function table_name() {
        global $wpdb;
        return $wpdb->prefix . 'rla_leads_buffer';
    }

    public static function create_table() {
        global $wpdb;
        $table = self::table_name();
        $charset = $wpdb->get_charset_collate();

        $sql = "CREATE TABLE {$table} (
            id BIGINT UNSIGNED NOT NULL AUTO_INCREMENT,
            full_name VARCHAR(150) NOT NULL,
            phone VARCHAR(32) NOT NULL,
            email VARCHAR(200) NULL,
            job_type VARCHAR(100) NOT NULL,
            zip_code VARCHAR(10) NOT NULL,
            details TEXT NULL,
            sms_transactional_consent TINYINT(1) NOT NULL DEFAULT 0,
            sms_marketing_consent TINYINT(1) NOT NULL DEFAULT 0,
            sync_status VARCHAR(32) NOT NULL DEFAULT 'pending',
            remote_lead_id VARCHAR(64) NULL,
            last_error TEXT NULL,
            created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
            PRIMARY KEY (id)
        ) {$charset};";

        require_once ABSPATH . 'wp-admin/includes/upgrade.php';
        dbDelta($sql);
    }

    public static function insert_and_forward($payload) {
        global $wpdb;
        $table = self::table_name();

        $wpdb->insert($table, [
            'full_name'                 => $payload['full_name'],
            'phone'                     => $payload['phone'],
            'email'                     => $payload['email'],
            'job_type'                  => $payload['job_type'],
            'zip_code'                  => $payload['zip_code'],
            'details'                   => $payload['details'],
            'sms_transactional_consent' => $payload['sms_transactional_consent'] ? 1 : 0,
            'sms_marketing_consent'     => $payload['sms_marketing_consent'] ? 1 : 0,
            'sync_status'               => 'pending',
        ]);
        $local_id = (int) $wpdb->insert_id;

        return self::forward_row($local_id, $payload);
    }

    public static function forward_row($local_id, $payload) {
        global $wpdb;
        $table = self::table_name();
        $opts = RLA_Settings::get();
        $endpoint = untrailingslashit($opts['api_base_url']) . '/api/v1/leads';

        $body = [
            'tenant_slug'               => $opts['tenant_slug'],
            'full_name'                 => $payload['full_name'],
            'phone'                     => $payload['phone'],
            'email'                     => $payload['email'] ?: null,
            'job_type'                  => $payload['job_type'],
            'zip_code'                  => $payload['zip_code'],
            'details'                   => $payload['details'] ?: null,
            'sms_transactional_consent' => (bool) $payload['sms_transactional_consent'],
            'sms_marketing_consent'     => (bool) $payload['sms_marketing_consent'],
            'source'                    => 'wordpress',
        ];

        $response = wp_remote_post($endpoint, [
            'headers' => ['Content-Type' => 'application/json'],
            'body'    => wp_json_encode($body),
            'timeout' => 12,
        ]);

        if (is_wp_error($response)) {
            $wpdb->update($table, [
                'sync_status' => 'pending_retry',
                'last_error'  => $response->get_error_message(),
            ], ['id' => $local_id]);

            return [
                'ok'                   => true,
                'buffered_only'        => true,
                'confirmation_message' => 'Thanks ' . $payload['full_name'] . '! Your quote request has been saved and will sync shortly.',
                'sheets_sync_status'   => 'buffered_wp',
                'demo_inspector_url'   => $opts['demo_inspector'],
            ];
        }

        $code = wp_remote_retrieve_response_code($response);
        $decoded = json_decode(wp_remote_retrieve_body($response), true);

        if ($code >= 200 && $code < 300 && is_array($decoded)) {
            $wpdb->update($table, [
                'sync_status'    => 'synced',
                'remote_lead_id' => $decoded['id'] ?? '',
                'last_error'     => null,
            ], ['id' => $local_id]);

            $decoded['ok'] = true;
            $decoded['buffered_only'] = false;
            return $decoded;
        }

        $err_msg = 'Validation or server error (HTTP ' . $code . ')';
        if (is_array($decoded) && isset($decoded['detail'])) {
            if (is_array($decoded['detail'])) {
                $msgs = array_map(function ($d) { return $d['msg'] ?? ''; }, $decoded['detail']);
                $err_msg = implode(' ', array_filter($msgs));
            } else {
                $err_msg = (string) $decoded['detail'];
            }
        }

        $wpdb->update($table, [
            'sync_status' => ($code === 422 ? 'validation_failed' : 'pending_retry'),
            'last_error'  => $err_msg,
        ], ['id' => $local_id]);

        return [
            'ok'      => false,
            'status'  => $code,
            'message' => $err_msg,
        ];
    }

    public static function retry_pending_leads() {
        global $wpdb;
        $table = self::table_name();
        $rows = $wpdb->get_results("SELECT * FROM {$table} WHERE sync_status = 'pending_retry' ORDER BY id ASC LIMIT 20");
        foreach ($rows as $row) {
            self::forward_row((int) $row->id, [
                'full_name'                 => $row->full_name,
                'phone'                     => $row->phone,
                'email'                     => $row->email,
                'job_type'                  => $row->job_type,
                'zip_code'                  => $row->zip_code,
                'details'                   => $row->details,
                'sms_transactional_consent' => (bool) $row->sms_transactional_consent,
                'sms_marketing_consent'     => (bool) $row->sms_marketing_consent,
            ]);
        }
    }

    public static function recent_leads($limit = 10) {
        global $wpdb;
        $table = self::table_name();
        return $wpdb->get_results($wpdb->prepare("SELECT * FROM {$table} ORDER BY id DESC LIMIT %d", $limit));
    }
}
