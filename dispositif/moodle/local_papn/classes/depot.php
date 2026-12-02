<?php
namespace local_papn;

use context_course;
use core\exception\moodle_exception;
use core_courseformat\formatactions;
use stdClass;

defined('MOODLE_INTERNAL') || die();

/**
 * Ce que les deux fonctions partagent : les garde-fous et la création d'une activité masquée.
 * Le greffon ne modifie ni ne supprime rien ; il crée, masqué, dans un seul cours, pour un seul compte.
 */
class depot {

    /** Taille maximale d'un texte reçu (page, intro ou fichier GIFT). */
    const TAILLE_MAX = 200000;

    /**
     * Vérifie le compte, le cours, la capacité et la semaine ; renvoie le cours et son contexte.
     */
    public static function verifier(int $courseid, string $semaine): array {
        global $DB, $USER;
        $permis = (int) get_config('local_papn', 'courseid');
        $compte = (string) get_config('local_papn', 'username');
        if (!$permis || $compte === '') {
            self::refuser('greffon non configuré (cours ou compte manquant)');
        }
        if ($courseid !== $permis) {
            self::refuser("cours {$courseid} non autorisé");
        }
        if ($USER->username !== $compte) {
            self::refuser('compte non autorisé');
        }
        if (!preg_match('/^\d{4}-S\d{2}$/', $semaine)) {
            self::refuser('semaine attendue sous la forme 2026-S49');
        }
        $context = context_course::instance($courseid);
        require_capability('local/papn:deposer', $context);
        $course = $DB->get_record('course', ['id' => $courseid], '*', MUST_EXIST);
        return [$course, $context];
    }

    public static function refuser(string $motif): void {
        throw new moodle_exception('refus', 'local_papn', '', $motif);
    }

    /** Une semaine ne se dépose qu'une fois : l'identifiant de l'activité fait foi. */
    public static function idnumber(string $semaine, string $quoi): string {
        return "papn-{$semaine}-{$quoi}";
    }

    public static function deja(stdClass $course, string $idnumber): void {
        global $DB;
        if ($DB->record_exists('course_modules', ['course' => $course->id, 'idnumber' => $idnumber])) {
            self::refuser("déjà déposé ({$idnumber}) : rien n'a été créé");
        }
    }

    public static function texte(string $t, string $quoi): string {
        if (trim($t) === '') {
            self::refuser("{$quoi} vide");
        }
        if (strlen($t) > self::TAILLE_MAX) {
            self::refuser("{$quoi} trop long");
        }
        return $t;
    }

    /**
     * Crée une activité masquée dans la section donnée, comme create_module() de Moodle,
     * mais sans exiger moodle/course:manageactivities : le compte de dépôt n'a que local/papn:deposer.
     */
    public static function creer_activite(stdClass $course, int $section, stdClass $info): stdClass {
        global $CFG, $DB;
        require_once($CFG->dirroot . '/course/lib.php');
        require_once($CFG->dirroot . '/course/modlib.php');
        if ($section < 0 || $section > 50) {
            self::refuser('numéro de section hors limites');
        }
        if (!get_fast_modinfo($course)->get_section_info($section)) {
            formatactions::section($course)->create_if_missing([$section]);
        }
        $module = $DB->get_record('modules', ['name' => $info->modulename], '*', MUST_EXIST);
        $info->module = $module->id;
        $info->course = $course->id;
        $info->section = $section;
        $info->visible = 0;
        $info->visibleoncoursepage = 1;
        $info->groupmode = 0;
        $info->groupingid = 0;
        return add_moduleinfo($info, $course, null);
    }

    /** Champ éditeur attendu par add_moduleinfo() pour une introduction. */
    public static function editeur(string $html): array {
        return ['text' => $html, 'format' => FORMAT_HTML, 'itemid' => file_get_unused_draft_itemid()];
    }
}
