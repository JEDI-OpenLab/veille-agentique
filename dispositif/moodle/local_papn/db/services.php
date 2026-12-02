<?php
defined('MOODLE_INTERNAL') || die();
// Les fonctions ne sont ajoutées à aucun service : l'administrateur les ajoute lui-même au service « PAPN ».
$functions = [
    'local_papn_creer_page' => [
        'classname'    => 'local_papn\external\creer_page',
        'description'  => 'Crée une page masquée dans le cours PAPN (une seule par semaine).',
        'type'         => 'write',
        'capabilities' => 'local/papn:deposer',
    ],
    'local_papn_creer_test' => [
        'classname'    => 'local_papn\external\creer_test',
        'description'  => 'Importe des questions GIFT dans la banque du cours PAPN et crée un test masqué (un seul par semaine).',
        'type'         => 'write',
        'capabilities' => 'local/papn:deposer',
    ],
];
