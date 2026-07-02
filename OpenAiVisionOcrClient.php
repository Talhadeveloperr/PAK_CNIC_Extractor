<?php
namespace UogBot\Integration;

defined('BASEPATH') or exit('No direct script access allowed');

/**
 * CNIC reader backed by OpenAI's vision API.
 *
 * Interim engine: until a local self-hosted vision model is deployed, CNIC
 * images are sent to OpenAI. The raw image is held only in memory for the
 * duration of the call and never persisted by this class.
 *
 * Swap for a LocalVisionOcrClient later — both implement CnicReaderInterface,
 * so the admission flow does not change.
 */
class OpenAiVisionOcrClient implements CnicReaderInterface
{
    /** @var string */
    private $apiKey;
    /** @var string */
    private $apiUrl = 'https://api.openai.com/v1/chat/completions';
    /**
     * Vision-capable model. gpt-4.1-mini is multimodal (accepts image inputs)
     * and is the same family the intent classifier already uses with this key,
     * so access is known-good. Swap to gpt-4o for higher OCR accuracy if the
     * key has access.
     */
    private $model;

    /** Strict extraction instruction — forces a single JSON object reply. */
    const PROMPT = <<<TXT
You are an OCR extraction engine for Pakistani CNIC (National Identity Card) images.
Read the card and return ONLY a single minified JSON object, no prose, no code fences:
{"name":"","father_name":"","cnic":"","dob":""}
Rules:
- name: the card holder's full name exactly as printed (English/Latin letters).
- father_name: value printed after "Father Name" / "Husband Name".
- cnic: the 13-digit Identity Number, formatted as #####-#######-#.
- dob: Date of Birth in YYYY-MM-DD.
- If a field is not legible, use an empty string for that field. Never guess.
- Output the JSON object and nothing else.
TXT;

    public function __construct(string $apiKey = null, string $model = 'gpt-4.1-mini')
    {
        // Reuse the key already configured for the bot rather than duplicating
        // the literal here.
        $this->apiKey = $apiKey ?: (new \UogBot\Admin\OpenAIChat())->getApiKey();
        $this->model  = $model;
    }

    public function extract(string $imageBytes, string $mime): array
    {
        $result = [
            'ok' => false, 'name' => null, 'father_name' => null,
            'cnic' => null, 'dob' => null, 'raw' => null, 'error' => null,
        ];

        if ($imageBytes === '') {
            $result['error'] = 'empty image';
            return $result;
        }
        $mime = $mime !== '' ? $mime : 'image/jpeg';
        $dataUrl = 'data:' . $mime . ';base64,' . base64_encode($imageBytes);

        $payload = [
            'model'    => $this->model,
            'messages' => [[
                'role'    => 'user',
                'content' => [
                    ['type' => 'text', 'text' => self::PROMPT],
                    ['type' => 'image_url', 'image_url' => ['url' => $dataUrl]],
                ],
            ]],
            'temperature'           => 0.0,
            'max_completion_tokens' => 300,
        ];

        $ch = curl_init($this->apiUrl);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_POST           => true,
            CURLOPT_POSTFIELDS     => json_encode($payload),
            CURLOPT_TIMEOUT        => 45,
            CURLOPT_CONNECTTIMEOUT => 10,
            CURLOPT_HTTPHEADER     => [
                'Content-Type: application/json',
                'Authorization: Bearer ' . $this->apiKey,
            ],
        ]);
        $raw     = curl_exec($ch);
        $curlErr = curl_errno($ch) ? curl_error($ch) : null;
        curl_close($ch);

        if ($curlErr !== null) {
            $result['error'] = 'curl: ' . $curlErr;
            $this->logError($result['error']);
            return $result;
        }

        $decoded = json_decode($raw, true);
        $content = $decoded['choices'][0]['message']['content'] ?? null;
        if (!is_string($content) || $content === '') {
            $result['error'] = $decoded['error']['message'] ?? 'no content in vision response';
            $this->logError($result['error']);
            return $result;
        }
        $result['raw'] = $content;

        $fields = $this->parseJsonObject($content);
        if ($fields === null) {
            $result['error'] = 'could not parse JSON from model output';
            $this->logError($result['error'] . ': ' . mb_substr($content, 0, 200));
            return $result;
        }

        $result['name']        = $this->cleanText($fields['name'] ?? '');
        $result['father_name'] = $this->cleanText($fields['father_name'] ?? '');
        $result['cnic']        = $this->normalizeCnic($fields['cnic'] ?? '');
        $result['dob']         = $this->normalizeDob($fields['dob'] ?? '');

        // "ok" means we got at least the CNIC number plus a name — the minimum
        // to proceed. Missing father/dob are surfaced for the user to correct.
        $result['ok'] = ($result['cnic'] !== null && $result['name'] !== null);
        return $result;
    }

    /** DMC/marksheet extraction + legitimacy prompt. {kind} is filled in. */
    const DMC_PROMPT = <<<TXT
You are an OCR + document-authenticity engine for Pakistani board result cards
(DMC / marksheet) issued by a BISE (Board of Intermediate & Secondary Education).
This image should be a {kind} result card. Return ONLY a single minified JSON
object, no prose, no code fences:
{"is_marksheet":false,"doc_type":"other","part":"","board":"","candidate_name":"","father_name":"","roll_no":"","year":"","obtained_marks":"","total_marks":"","has_board_logo":false,"has_official_stamp_or_signature":false,"looks_genuine":false,"confidence":0,"reason":""}
Rules:
- is_marksheet: true ONLY if this is a real SSC/HSSC result card / DMC / marksheet from a Pakistani board (not a blank form, app screenshot, hand-written note, CNIC, or unrelated image).
- doc_type: "matric" if this is a Matriculation / SSC / 10th class / O-Level result; "intermediate" if it is an Intermediate / HSSC / FA / FSc / ICS / I.Com / 11th or 12th class / A-Level result; otherwise "other".
- part: ONLY for intermediate — "1" if it is Part-I / First Year / 11th class; "2" if it is Part-II / Second Year / 12th class; "full" if it is a combined/annual HSSC result covering both years; "" if not intermediate or unclear.
- candidate_name / father_name: full names as printed (Latin letters).
- roll_no / year: as printed; empty if not clear.
- obtained_marks / total_marks: the OVERALL marks as integers (e.g. 850 and 1100); empty if not clearly printed. For Intermediate Part-I the total is usually around 505-555.
- has_board_logo: a board emblem/logo/monogram is visible.
- has_official_stamp_or_signature: an official stamp, seal, watermark, or signature is visible.
- looks_genuine: your overall judgement that this is a real, unaltered board document.
- confidence: 0-100 confidence in looks_genuine.
- reason: short reason when not a marksheet / not genuine / illegible.
- Never guess; use "" or false when unsure.
Output the JSON object and nothing else.
TXT;

    /**
     * Read a Matric/Intermediate DMC: extract marks + assess legitimacy.
     * $kind is 'matric' or 'intermediate' (used to tune the prompt).
     */
    public function readDmc(string $imageBytes, string $mime, string $kind = 'intermediate'): array
    {
        $out = [
            'ok' => false, 'is_marksheet' => false, 'doc_type' => 'other', 'part' => '',
            'candidate_name' => null, 'father_name' => null, 'roll_no' => null, 'year' => null,
            'obtained_marks' => null, 'total_marks' => null,
            'has_logo' => false, 'has_signature' => false,
            'looks_genuine' => false, 'confidence' => 0, 'reason' => null,
            'raw' => null, 'error' => null,
        ];
        if ($imageBytes === '') { $out['error'] = 'empty image'; return $out; }

        $label  = $kind === 'matric' ? 'Matric (SSC)' : 'Intermediate (HSSC)';
        $prompt = str_replace('{kind}', $label, self::DMC_PROMPT);
        $content = $this->callVision($prompt, $imageBytes, $mime, 400, $out['error']);
        if ($content === null) { $this->logError((string) $out['error']); return $out; }
        $out['raw'] = $content;

        $f = $this->parseJsonObject($content);
        if ($f === null) { $out['error'] = 'could not parse DMC JSON'; return $out; }

        $out['ok']             = true;
        $out['is_marksheet']   = !empty($f['is_marksheet']);
        $out['doc_type']       = in_array(($f['doc_type'] ?? ''), ['matric', 'intermediate'], true) ? $f['doc_type'] : 'other';
        $out['part']           = in_array((string) ($f['part'] ?? ''), ['1', '2', 'full'], true) ? (string) $f['part'] : '';
        $out['candidate_name'] = $this->cleanText($f['candidate_name'] ?? '');
        $out['father_name']    = $this->cleanText($f['father_name'] ?? '');
        $out['roll_no']        = $this->cleanText($f['roll_no'] ?? '');
        $out['year']           = $this->cleanText($f['year'] ?? '');
        $out['obtained_marks'] = is_numeric($f['obtained_marks'] ?? '') ? (float) $f['obtained_marks'] : null;
        $out['total_marks']    = is_numeric($f['total_marks'] ?? '') ? (float) $f['total_marks'] : null;
        $out['has_logo']       = !empty($f['has_board_logo']);
        $out['has_signature']  = !empty($f['has_official_stamp_or_signature']);
        $out['looks_genuine']  = !empty($f['looks_genuine']);
        $out['confidence']     = (int) ($f['confidence'] ?? 0);
        $out['reason']         = $this->cleanText($f['reason'] ?? '');
        return $out;
    }

    // ----------------------------------------------------------------
    // Helpers
    // ----------------------------------------------------------------

    /**
     * Shared vision call: returns the model's text content, or null on failure
     * (with the reason written to $error). Keeps readDmc()/extract() DRY.
     */
    private function callVision(string $prompt, string $imageBytes, string $mime, int $maxTokens, &$error): ?string
    {
        $mime = $mime !== '' ? $mime : 'image/jpeg';
        $dataUrl = 'data:' . $mime . ';base64,' . base64_encode($imageBytes);
        $payload = [
            'model'    => $this->model,
            'messages' => [[
                'role'    => 'user',
                'content' => [
                    ['type' => 'text', 'text' => $prompt],
                    ['type' => 'image_url', 'image_url' => ['url' => $dataUrl]],
                ],
            ]],
            'temperature'           => 0.0,
            'max_completion_tokens' => $maxTokens,
        ];
        $ch = curl_init($this->apiUrl);
        curl_setopt_array($ch, [
            CURLOPT_RETURNTRANSFER => true,
            CURLOPT_POST           => true,
            CURLOPT_POSTFIELDS     => json_encode($payload),
            CURLOPT_TIMEOUT        => 45,
            CURLOPT_CONNECTTIMEOUT => 10,
            CURLOPT_HTTPHEADER     => [
                'Content-Type: application/json',
                'Authorization: Bearer ' . $this->apiKey,
            ],
        ]);
        $raw     = curl_exec($ch);
        $curlErr = curl_errno($ch) ? curl_error($ch) : null;
        curl_close($ch);
        if ($curlErr !== null) { $error = 'curl: ' . $curlErr; return null; }

        $decoded = json_decode($raw, true);
        $content = $decoded['choices'][0]['message']['content'] ?? null;
        if (!is_string($content) || $content === '') {
            $error = $decoded['error']['message'] ?? 'no content in vision response';
            return null;
        }
        return $content;
    }

    /** Pull the first {...} JSON object out of the model output. */
    private function parseJsonObject(string $content)
    {
        $content = trim($content);
        // Strip ``` / ```json fences if the model added them despite instructions.
        $content = preg_replace('/^```(?:json)?|```$/m', '', $content);
        $start = strpos($content, '{');
        $end   = strrpos($content, '}');
        if ($start === false || $end === false || $end <= $start) {
            return null;
        }
        $json = substr($content, $start, $end - $start + 1);
        $obj  = json_decode($json, true);
        return is_array($obj) ? $obj : null;
    }

    private function cleanText($value): ?string
    {
        $value = is_string($value) ? trim($value) : '';
        $value = preg_replace('/\s+/u', ' ', $value);
        return $value !== '' ? $value : null;
    }

    /** Normalise to #####-#######-# when exactly 13 digits are present. */
    private function normalizeCnic($value): ?string
    {
        $digits = preg_replace('/\D/', '', (string)$value);
        if (strlen($digits) !== 13) {
            return $digits !== '' ? $digits : null; // surface partial for correction
        }
        return substr($digits, 0, 5) . '-' . substr($digits, 5, 7) . '-' . substr($digits, 12, 1);
    }

    /** Try common CNIC date formats and normalise to YYYY-MM-DD. */
    private function normalizeDob($value): ?string
    {
        $value = trim((string)$value);
        if ($value === '') {
            return null;
        }
        $formats = ['Y-m-d', 'd.m.Y', 'd/m/Y', 'd-m-Y', 'm/d/Y', 'd M Y', 'd F Y'];
        foreach ($formats as $fmt) {
            $dt = \DateTime::createFromFormat($fmt, $value);
            if ($dt instanceof \DateTime) {
                $errors = \DateTime::getLastErrors();
                if (empty($errors['warning_count']) && empty($errors['error_count'])) {
                    return $dt->format('Y-m-d');
                }
            }
        }
        return $value; // unparseable — surface as-is for the user to correct
    }

    private function logError(string $msg): void
    {
        if (function_exists('log_message')) {
            log_message('error', 'OpenAiVisionOcrClient: ' . $msg);
        }
    }
}
