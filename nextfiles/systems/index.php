<?php
/**
 * Sends whoever opens the folder of archives on nextfiles.previous.li to the
 * page that lists them, which says what each archive is and holds its checksum.
 * The status is 302 rather than 301, because a browser keeps a 301 for good and
 * the folder could then never show anything else.
 */
header('Location: /', true, 302);
exit;
