<?php
if (!defined('ABSPATH')) {
    exit;
}

class RLA_Form {
    public static function init() {
        add_action('wp_enqueue_scripts', [__CLASS__, 'enqueue_assets']);
        add_shortcode('roofing_quote_form', [__CLASS__, 'render_form_shortcode']);
        add_shortcode('roofing_landing_page', [__CLASS__, 'render_landing_shortcode']);
        add_action('rest_api_init', [__CLASS__, 'register_rest_routes']);
    }

    public static function enqueue_assets() {
        wp_enqueue_style('rla-style', RLA_PLUGIN_URL . 'assets/rla-style.css', [], '1.0.0');
        wp_enqueue_script('rla-form', RLA_PLUGIN_URL . 'assets/rla-form.js', [], '1.0.0', true);
        wp_localize_script('rla-form', 'RLA_CONFIG', [
            'submitUrl' => esc_url_raw(rest_url('rla/v1/submit')),
        ]);
    }

    public static function register_rest_routes() {
        register_rest_route('rla/v1', '/submit', [
            'methods'             => 'POST',
            'callback'            => [__CLASS__, 'handle_submit'],
            'permission_callback' => '__return_true',
        ]);
    }

    public static function handle_submit(WP_REST_Request $request) {
        $data = $request->get_json_params();
        if (!is_array($data)) {
            return new WP_REST_Response(['message' => 'Invalid JSON payload.'], 400);
        }

        $payload = [
            'full_name'                 => sanitize_text_field($data['full_name'] ?? ''),
            'phone'                     => sanitize_text_field($data['phone'] ?? ''),
            'email'                     => sanitize_email($data['email'] ?? ''),
            'job_type'                  => sanitize_text_field($data['job_type'] ?? 'Roof Replacement'),
            'zip_code'                  => sanitize_text_field($data['zip_code'] ?? ''),
            'details'                   => sanitize_textarea_field($data['details'] ?? ''),
            'sms_transactional_consent' => !empty($data['sms_transactional_consent']),
            'sms_marketing_consent'     => !empty($data['sms_marketing_consent']),
        ];

        $result = RLA_Buffer::insert_and_forward($payload);
        if (empty($result['ok'])) {
            return new WP_REST_Response(['message' => $result['message'] ?? 'Submission failed.'], $result['status'] ?? 400);
        }

        return new WP_REST_Response($result, 200);
    }

    public static function render_form_shortcode() {
        $opts = RLA_Settings::get();
        $privacy_url = home_url('/privacy-policy/');
        $terms_url = home_url('/terms-of-service/');

        ob_start();
        ?>
        <div class="rla-card" id="quote-form-card">
            <h2>Request Your Free Roof Quote</h2>
            <p class="rla-sub">Takes 45 seconds. Instant estimator alert, zero spam.</p>
            <form id="rla-quote-form" class="rla-form-grid" novalidate>
                <div>
                    <label class="rla-label" for="rla_full_name">Full Name *</label>
                    <input id="rla_full_name" name="full_name" type="text" placeholder="John Smith" required />
                </div>
                <div class="rla-row-2">
                    <div>
                        <label class="rla-label" for="rla_phone">Phone Number *</label>
                        <input id="rla_phone" name="phone" type="tel" placeholder="(512) 555-0142" required />
                    </div>
                    <div>
                        <label class="rla-label" for="rla_zip_code">ZIP Code *</label>
                        <input id="rla_zip_code" name="zip_code" type="text" placeholder="75201" maxlength="10" required />
                    </div>
                </div>
                <div class="rla-row-2">
                    <div>
                        <label class="rla-label" for="rla_job_type">Service Needed *</label>
                        <select id="rla_job_type" name="job_type" required>
                            <option value="Roof Replacement">Roof Replacement</option>
                            <option value="Storm / Hail Damage Repair">Storm / Hail Damage Repair</option>
                            <option value="Leak Repair">Leak Repair</option>
                            <option value="Free Roof Inspection">Free Roof Inspection</option>
                            <option value="Commercial Roofing">Commercial Roofing</option>
                        </select>
                    </div>
                    <div>
                        <label class="rla-label" for="rla_email">Email (Optional)</label>
                        <input id="rla_email" name="email" type="email" placeholder="john@example.com" />
                    </div>
                </div>
                <div>
                    <label class="rla-label" for="rla_details">Job Details (Optional)</label>
                    <textarea id="rla_details" name="details" placeholder="Roof age, leak location, or preferred callback time..."></textarea>
                </div>

                <div class="rla-consent-box">
                    <label class="rla-consent-item">
                        <input type="checkbox" id="rla_sms_transactional" name="sms_transactional_consent" />
                        <span>
                            <strong>SMS Quote &amp; Appointment Updates (Optional):</strong> I agree to receive transactional text messages from
                            <strong><?php echo esc_html($opts['business_name']); ?></strong> regarding my quote request and inspection scheduling.
                            Msg frequency varies (1–3 msgs/request). Msg &amp; data rates may apply. Reply <strong>STOP</strong> to opt out, <strong>HELP</strong> for help.
                        </span>
                    </label>

                    <label class="rla-consent-item">
                        <input type="checkbox" id="rla_sms_marketing" name="sms_marketing_consent" />
                        <span>
                            <strong>Seasonal Offers (Optional):</strong> I also agree to receive occasional promotional roof-care offers by SMS.
                            Consent is not a condition of service. Reply <strong>STOP</strong> anytime.
                        </span>
                    </label>

                    <div>
                        By submitting, you agree to our <a href="<?php echo esc_url($privacy_url); ?>" target="_blank">Privacy Policy</a>
                        and <a href="<?php echo esc_url($terms_url); ?>" target="_blank">Terms of Service</a>.
                    </div>
                </div>

                <button class="rla-submit-btn" type="submit" id="rla-submit-btn">Get My Fast Roof Estimate</button>
                <div id="rla-form-alert" class="rla-alert" role="status"></div>
            </form>
        </div>
        <?php
        return ob_get_clean();
    }

    public static function render_landing_shortcode() {
        $opts = RLA_Settings::get();
        $tel = preg_replace('/[^0-9+]/', '', $opts['phone']);
        ob_start();
        ?>
        <?php if ($opts['show_demo_bar'] === '1') : ?>
        <div class="rla-demo-bar">
            <span><strong>WordPress Migration-Ready Demo</strong> — Export via <em>All-in-One WP Migration</em> or customize in WP Admin Settings:</span>
            <?php if (!empty($opts['demo_inspector'])) : ?>
                <a href="<?php echo esc_url($opts['demo_inspector']); ?>" target="_blank">Open Live Notification &amp; Sheet Inspector →</a>
            <?php endif; ?>
            <a href="<?php echo esc_url(admin_url('options-general.php?page=roofing-lead-automation')); ?>">WP Plugin Settings →</a>
        </div>
        <?php endif; ?>

        <nav class="rla-nav">
            <div class="rla-nav-inner">
                <div class="rla-brand">
                    <span class="rla-brand-icon">LS</span>
                    <span><?php echo esc_html($opts['business_name']); ?></span>
                </div>
                <a class="rla-call-btn" href="tel:<?php echo esc_attr($tel); ?>">Call <?php echo esc_html($opts['phone']); ?></a>
            </div>
        </nav>

        <section class="rla-hero">
            <div class="rla-hero-inner">
                <div>
                    <span class="rla-eyebrow"><?php echo esc_html($opts['service_area']); ?> · Licensed &amp; Insured</span>
                    <h1>Fast, Honest Roof Estimates — Without Waiting Days for a Callback.</h1>
                    <p class="rla-lead">
                        Whether you have storm damage, an active leak, or an aging shingle roof, our local estimator
                        reviews your request immediately and follows up fast.
                    </p>
                    <ul class="rla-trust-list">
                        <li>✓ Instant request confirmation &amp; direct estimator alert</li>
                        <li>✓ Free 21-point photo roof inspection &amp; written quote</li>
                        <li>✓ Shingle, metal, flat roof &amp; hail storm insurance help</li>
                        <li>✓ Powered by portable WordPress + FastAPI automation</li>
                    </ul>
                </div>
                <div>
                    <?php echo self::render_form_shortcode(); ?>
                </div>
            </div>
        </section>

        <section class="rla-section">
            <h2>Roofing Services We Handle</h2>
            <p class="rla-section-sub">Straightforward work, clear pricing, and fast response from local crews.</p>
            <div class="rla-grid-3">
                <div class="rla-box">
                    <h3>Full Roof Replacement</h3>
                    <p>Architectural asphalt shingles, standing-seam metal, and complete tear-off with clean magnet sweep.</p>
                </div>
                <div class="rla-box">
                    <h3>Storm &amp; Hail Repair</h3>
                    <p>Rapid emergency tarping, photo documentation for your adjuster, and code-compliant restoration.</p>
                </div>
                <div class="rla-box">
                    <h3>Active Leak Diagnostics</h3>
                    <p>Flashing, chimney, valley, and pipe-boot repairs pinpointed quickly before drywall damage spreads.</p>
                </div>
            </div>
        </section>

        <section class="rla-section" style="padding-top: 0;">
            <h2>Illustrative Customer Feedback</h2>
            <p class="rla-section-sub">Fictional demo placeholders — replaced with your verified Google reviews at launch.</p>
            <div class="rla-grid-3">
                <div class="rla-box">
                    <span class="rla-sample-tag">Sample Demo Review (Illustrative)</span>
                    <p>"Submitted the quote form after a hailstorm and got a call back in 15 minutes. Cleanest job site we've seen."</p>
                    <strong>— Sample Homeowner, Austin TX</strong>
                </div>
                <div class="rla-box">
                    <span class="rla-sample-tag">Sample Demo Review (Illustrative)</span>
                    <p>"Clear written estimate, showed up on time, and fixed our valley leak the very next morning."</p>
                    <strong>— Sample Homeowner, Dallas TX</strong>
                </div>
                <div class="rla-box">
                    <span class="rla-sample-tag">Sample Demo Review (Illustrative)</span>
                    <p>"No pushy sales pitch—just honest photos of our roof and a fair replacement price."</p>
                    <strong>— Sample Homeowner, Round Rock TX</strong>
                </div>
            </div>
        </section>

        <footer class="rla-footer">
            <div><strong><?php echo esc_html($opts['business_name']); ?></strong> · <?php echo esc_html($opts['service_area']); ?> · <?php echo esc_html($opts['phone']); ?></div>
            <div style="margin-top:8px;">
                <a href="<?php echo esc_url(home_url('/privacy-policy/')); ?>">Privacy Policy</a> ·
                <a href="<?php echo esc_url(home_url('/terms-of-service/')); ?>">Terms of Service</a>
            </div>
        </footer>
        <?php
        return ob_get_clean();
    }
}
