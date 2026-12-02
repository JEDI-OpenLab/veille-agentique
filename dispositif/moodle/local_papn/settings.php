<?php
defined('MOODLE_INTERNAL') || die();
if ($hassiteconfig) {
    $settings = new admin_settingpage('local_papn', get_string('pluginname', 'local_papn'));
    $settings->add(new admin_setting_configtext('local_papn/courseid', get_string('courseid', 'local_papn'),
        get_string('courseid_desc', 'local_papn'), 0, PARAM_INT));
    $settings->add(new admin_setting_configtext('local_papn/username', get_string('username', 'local_papn'),
        get_string('username_desc', 'local_papn'), '', PARAM_USERNAME));
    $ADMIN->add('localplugins', $settings);
}
