<?php
namespace local_papn\external;

use context_module;
use core_external\external_api;
use core_external\external_function_parameters;
use core_external\external_single_structure;
use core_external\external_value;
use core_question\local\bank\question_bank_helper;
use local_papn\depot;
use stdClass;

defined('MOODLE_INTERNAL') || die();

/**
 * Importe les questions GIFT de la semaine dans la banque du cours
 * (catégorie « Conception PAPN » / semaine), puis crée un test masqué qui les reprend toutes.
 */
class creer_test extends external_api {

    public static function execute_parameters(): external_function_parameters {
        return new external_function_parameters([
            'courseid' => new external_value(PARAM_INT, 'cours'),
            'section'  => new external_value(PARAM_INT, 'numéro de la section'),
            'semaine'  => new external_value(PARAM_RAW, 'semaine, par exemple 2026-S49'),
            'nom'      => new external_value(PARAM_TEXT, 'nom du test'),
            'intro'    => new external_value(PARAM_RAW, 'présentation du test, en HTML', VALUE_DEFAULT, ''),
            'gift'     => new external_value(PARAM_RAW, 'questions au format GIFT'),
        ]);
    }

    public static function execute(int $courseid, int $section, string $semaine, string $nom, string $intro, string $gift): array {
        global $CFG, $DB;
        $p = self::validate_parameters(self::execute_parameters(), compact('courseid', 'section', 'semaine', 'nom', 'intro', 'gift'));
        [$course, $context] = depot::verifier($p['courseid'], $p['semaine']);
        self::validate_context($context);
        require_once($CFG->libdir . '/questionlib.php');
        require_once($CFG->dirroot . '/question/format.php');
        require_once($CFG->dirroot . '/question/format/gift/format.php');
        require_once($CFG->dirroot . '/mod/quiz/lib.php');
        require_once($CFG->dirroot . '/mod/quiz/locallib.php');
        $idnumber = depot::idnumber($p['semaine'], 'test');
        depot::deja($course, $idnumber);
        depot::texte($p['gift'], 'fichier GIFT');

        // 1. La banque du cours (pas celle du test), et la catégorie de la semaine, qui doit être neuve.
        $banque = question_bank_helper::get_default_open_instance_system_type($course, true);
        $bankcontext = context_module::instance($banque->id);
        $haut = question_get_top_category($bankcontext->id, true);
        $parent = self::categorie($bankcontext->id, $haut->id, 'Conception PAPN');
        if ($DB->record_exists('question_categories', ['contextid' => $bankcontext->id, 'parent' => $parent->id, 'name' => $p['semaine']])) {
            depot::refuser("la catégorie {$p['semaine']} existe déjà dans la banque : rien n'a été importé");
        }
        $categorie = self::categorie($bankcontext->id, $parent->id, $p['semaine']);

        // 2. L'import GIFT, sans tenir compte de la catégorie écrite dans le fichier.
        $fichier = make_request_directory() . '/questions.gift';
        file_put_contents($fichier, $p['gift']);
        $format = new \qformat_gift();
        $format->setCategory($categorie);
        $format->setContexts([$bankcontext]);
        $format->setCourse($course);
        $format->setFilename($fichier);
        $format->setRealfilename('questions.gift');
        $format->setMatchgrades('error');
        $format->setCatfromfile(false);
        $format->setContextfromfile(false);
        $format->setStoponerror(true);
        $format->set_display_progress(false);
        ob_start();
        $ok = $format->importpreprocess() && $format->importprocess() && $format->importpostprocess();
        $sortie = trim(strip_tags(ob_get_clean()));
        if (!$ok || !$format->questionids) {
            depot::refuser('import GIFT impossible : ' . \core_text::substr($sortie, 0, 300));
        }

        // 3. Le test, masqué, avec retour immédiat et propositions mélangées, puis ses questions.
        $info = new stdClass();
        $colonnes = $DB->get_columns('quiz');
        foreach ((array) get_config('quiz') as $cle => $valeur) {
            if (isset($colonnes[$cle]) && !in_array($cle, ['id', 'course', 'name', 'intro'])) {
                $info->$cle = $valeur;
            }
        }
        $info->modulename = 'quiz';
        $info->name = \core_text::substr(trim($p['nom']), 0, 255) ?: 'Test ' . $p['semaine'];
        $info->cmidnumber = $idnumber;
        $info->introeditor = depot::editeur($p['intro']);
        $info->quizpassword = '';
        $info->preferredbehaviour = 'immediatefeedback';
        $info->shuffleanswers = 1;
        $info->questionsperpage = 1;
        $info->navmethod = 'free';
        $info->attempts = 0;
        $info->timeopen = 0;
        $info->timeclose = 0;
        $info->timelimit = 0;
        $info->grade = 10;
        $info->sumgrades = 0;
        // Tout montrer, pendant et après : c'est un test pour apprendre, pas un examen.
        foreach (['attempt', 'correctness', 'maxmarks', 'marks', 'specificfeedback', 'generalfeedback', 'rightanswer', 'overallfeedback'] as $champ) {
            foreach (['during', 'immediately', 'open', 'closed'] as $quand) {
                $info->{$champ . $quand} = 1;
            }
        }
        $cm = depot::creer_activite($course, $p['section'], $info);
        $quiz = $DB->get_record('quiz', ['id' => $cm->instance], '*', MUST_EXIST);
        $quiz->cmid = $cm->coursemodule;
        foreach ($format->questionids as $qid) {
            quiz_add_quiz_question($qid, $quiz, 0);
        }
        \mod_quiz\quiz_settings::create($quiz->id)->get_grade_calculator()->recompute_quiz_sumgrades();

        return ['cmid' => (int) $cm->coursemodule, 'idnumber' => $idnumber, 'questions' => count($format->questionids),
                'categorie' => 'Conception PAPN/' . $p['semaine'], 'visible' => false];
    }

    /** Trouve ou crée une catégorie de questions sous un parent. */
    private static function categorie(int $contextid, int $parent, string $nom): stdClass {
        global $DB;
        $c = $DB->get_record('question_categories', ['contextid' => $contextid, 'parent' => $parent, 'name' => $nom]);
        if ($c) {
            return $c;
        }
        $c = (object) ['name' => $nom, 'contextid' => $contextid, 'info' => '', 'infoformat' => FORMAT_HTML,
                       'parent' => $parent, 'sortorder' => 999, 'stamp' => make_unique_id_code(), 'idnumber' => null];
        $c->id = $DB->insert_record('question_categories', $c);
        return $c;
    }

    public static function execute_returns(): external_single_structure {
        return new external_single_structure([
            'cmid'      => new external_value(PARAM_INT, 'test créé'),
            'idnumber'  => new external_value(PARAM_RAW, 'identifiant du test'),
            'questions' => new external_value(PARAM_INT, 'questions importées et ajoutées'),
            'categorie' => new external_value(PARAM_RAW, 'catégorie de la banque du cours'),
            'visible'   => new external_value(PARAM_BOOL, 'toujours faux : un humain le rend visible'),
        ]);
    }
}
