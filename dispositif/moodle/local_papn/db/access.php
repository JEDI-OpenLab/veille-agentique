<?php
defined('MOODLE_INTERNAL') || die();
$capabilities = [
    // Déposer une page et un test masqués dans le cours désigné par les réglages du greffon.
    'local/papn:deposer' => [
        'riskbitmask'  => RISK_XSS | RISK_CONFIG,
        'captype'      => 'write',
        'contextlevel' => CONTEXT_COURSE,
        'archetypes'   => [],
    ],
];
