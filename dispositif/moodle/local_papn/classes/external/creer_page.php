<?php
namespace local_papn\external;

use core_external\external_api;
use core_external\external_function_parameters;
use core_external\external_single_structure;
use core_external\external_value;
use local_papn\depot;
use stdClass;

defined('MOODLE_INTERNAL') || die();

/** Crée la page de la semaine, masquée. */
class creer_page extends external_api {

    public static function execute_parameters(): external_function_parameters {
        return new external_function_parameters([
            'courseid' => new external_value(PARAM_INT, 'cours'),
            'section'  => new external_value(PARAM_INT, 'numéro de la section'),
            'semaine'  => new external_value(PARAM_RAW, 'semaine, par exemple 2026-S49'),
            'nom'      => new external_value(PARAM_TEXT, 'nom de la page'),
            'contenu'  => new external_value(PARAM_RAW, 'contenu HTML de la page'),
        ]);
    }

    public static function execute(int $courseid, int $section, string $semaine, string $nom, string $contenu): array {
        global $CFG;
        $p = self::validate_parameters(self::execute_parameters(), compact('courseid', 'section', 'semaine', 'nom', 'contenu'));
        [$course, $context] = depot::verifier($p['courseid'], $p['semaine']);
        self::validate_context($context);
        require_once($CFG->dirroot . '/mod/page/lib.php');
        require_once($CFG->libdir . '/resourcelib.php');
        $idnumber = depot::idnumber($p['semaine'], 'page');
        depot::deja($course, $idnumber);

        $info = new stdClass();
        $info->modulename = 'page';
        $info->name = \core_text::substr(trim($p['nom']), 0, 255) ?: 'Page ' . $p['semaine'];
        $info->cmidnumber = $idnumber;
        $info->introeditor = depot::editeur('');
        $info->page = ['text' => depot::texte($p['contenu'], 'contenu'), 'format' => FORMAT_HTML,
                       'itemid' => file_get_unused_draft_itemid()];
        $info->display = RESOURCELIB_DISPLAY_OPEN;
        $info->printintro = 0;
        $info->printlastmodified = 1;
        $info->revision = 1;
        $cm = depot::creer_activite($course, $p['section'], $info);
        return ['cmid' => (int) $cm->coursemodule, 'idnumber' => $idnumber, 'visible' => false];
    }

    public static function execute_returns(): external_single_structure {
        return new external_single_structure([
            'cmid'     => new external_value(PARAM_INT, 'activité créée'),
            'idnumber' => new external_value(PARAM_RAW, 'identifiant de l’activité'),
            'visible'  => new external_value(PARAM_BOOL, 'toujours faux : un humain la rend visible'),
        ]);
    }
}
