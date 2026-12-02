<?php
// Greffon PAPN : dépôt d'une page et d'un test dans un seul cours, par service web, sans IA.
defined('MOODLE_INTERNAL') || die();
$plugin->component = 'local_papn';
$plugin->version   = 2026120200;
$plugin->requires  = 2025041400; // Moodle 5.0 : banques de questions rattachées à une activité.
$plugin->maturity  = MATURITY_ALPHA;
$plugin->release   = '0.1';
