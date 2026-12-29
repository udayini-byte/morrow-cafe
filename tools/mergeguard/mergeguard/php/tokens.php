<?php
// Tokenizes PHP source received on stdin. It parses the code; it never runs it.
// Input: {"files": {path: source}}   Output: {path: {"tokens": [[type, text, line]]} | {"error": {...}}}
$input = json_decode(stream_get_contents(STDIN), true);
$out = [];
foreach ($input['files'] as $path => $code) {
    try {
        $tokens = [];
        foreach (PhpToken::tokenize($code, TOKEN_PARSE) as $t) {
            if ($t->isIgnorable()) {
                continue;
            }
            $tokens[] = [$t->getTokenName(), $t->text, $t->line];
        }
        $out[$path] = ['tokens' => $tokens];
    } catch (ParseError $e) {
        $out[$path] = ['error' => ['message' => $e->getMessage(), 'line' => $e->getLine()]];
    }
}
echo json_encode((object) $out, JSON_INVALID_UTF8_SUBSTITUTE);
