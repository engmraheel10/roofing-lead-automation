<!DOCTYPE html>
<html <?php language_attributes(); ?>>
<head>
    <meta charset="<?php bloginfo('charset'); ?>" />
    <meta name="viewport" content="width=device-width, initial-scale=1.0" />
    <?php wp_head(); ?>
</head>
<body <?php body_class(); ?>>
<?php wp_body_open(); ?>

<?php if (is_front_page() || is_home()) : ?>
    <?php echo do_shortcode('[roofing_landing_page]'); ?>
<?php else : ?>
    <main style="max-width:780px;margin:40px auto;padding:0 20px;">
        <p><a href="<?php echo esc_url(home_url('/')); ?>" style="color:#d97706;font-weight:700;">← Back to Home</a></p>
        <?php while (have_posts()) : the_post(); ?>
            <h1><?php the_title(); ?></h1>
            <div><?php the_content(); ?></div>
        <?php endwhile; ?>
    </main>
<?php endif; ?>

<?php wp_footer(); ?>
</body>
</html>
