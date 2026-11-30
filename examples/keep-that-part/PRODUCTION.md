# How we made “Keep That Part”

Fort Rock Media wanted a whole song after hearing its short autotuned name tag. The chorus line “The pencil’s in the band” gives the verses something to prove. A pencil hits the desk a little early. The singer tidies it up, misses the sound, tries putting it on the beat, and finally gives the pencil a solo. “My eyes say yes / My feet have other plans” gives the listener a vote in the experiment. [Listen to the finished song](https://www.youtube.com/watch?v=f8JueZYycUA)

Shane called it his favorite EPRS song so far. He praised the song before asking for the whale video. That makes the audio worth studying on its own. Our working hypothesis is that a listener can follow a small musical decision more readily when they can hear its consequences. The performance of the vocal and the dry humor are other plausible reasons this one landed.

## Listen for the edit

| Song time | What the band does |
| --- | --- |
| 0:00–0:22 | “Wait. Play that back.” Two synthesized pencil taps land about 161 and 81 milliseconds before the snare. At “I clean it up,” the taps disappear. A lone kick leaves a hole under “right there.” |
| 0:22–0:40 | “Keep that part” climbs D–F♯–A. Each of the four short chorus lines gets two bars. There is time to remember the answer before the next line arrives. |
| 0:40–0:58 | The pencil moves onto the beat. The bass and backbeat give the ear a reference. Its early placement returns just before the singer calls for the solo. |
| 0:58–1:07 | The singer hands over the floor. At 1:02 the band drops out for two bars. Twenty-six strikes trade between the eraser, pencil side and desk edge, including two accelerating rolls. The last pair cues the band back in. |
| 1:07–1:30 | The chorus comes back with a second voice on four held vowels. Picked octaves answer in the spaces between lines. One last “Keep that part,” a wood tap and a decaying D6 chord finish the song. This section also works as the 23-second jingle. |

The producer compared two eight-bar sketches at matched loudness. One put the pencil on the beat over long bass notes and a half-time snare. The other anticipated a backbeat on two and four over moving bass. An audio reviewer preferred the roomier sketch for a witty vocal. The producer kept the early taps because moving them later gave verse two something the listener could feel. An early arrangement also let the drums play straight through “there’s a hole.” Muting them there made the lyric audible as an event. The [cue sheet](cues.json) gives the timing of the released performance.

## Build a sung performance one phrase at a time

The team used local Qwen3-TTS to make 19 fresh phrase takes in Shane’s authorized synthetic voice, including a separate performance of the returning chorus. The vocal score assigned each syllable an attack, release and target pitch. Rubber Band stretched the voiced middle of each syllable while preserving the consonant edges. EPRS used WORLD through PyWorld to tune the result to the written notes. The band, pencil and lead were printed separately against one 108 BPM clock.

The first full mix exposed two expensive syllables. “Before” got clipped in the line that explains the whole groove, and the *t* in “Fort” blurred into “Rock.” New takes gave both words room. For “part,” generating a longer phrase such as “Keep that part, right there” supplied a steadier vowel to hold. The producer cropped it before the following word. Later mixes dipped the band about 1.5 dB around 2.4 kHz while the singer was active. On the returning chorus, the harmony entered after the consonants so one voice still pronounced the words.

Four full mixes survived for comparison. Codex coordinated the arrangement and voice work against the same bar map. Gemini listened to the rendered mixes without a lyric sheet. Local Whisper supplied a separate transcription check. The final audio listener recovered the four chorus lines and the company name and described the unaccompanied pencil solo. It heard the octave strings as horn-like replies. “Media” still wavers, and Whisper sometimes heard “For Rock.” Shane’s preference applies to the finished performance. Which edit mattered most to him remains open.

## Try the idea on another song

Pick a different sound with a recognizable action. Write one line that gives it a reason to enter. Render two short versions with the vocal, changing where the sound lands or what the band does when it disappears. Match their loudness and play them without a picture or lyric sheet. Ask what changed, which line came back to mind, and which version the listener wants to hear again.

Keep a plain version for comparison. A quiet ballad might gain more from one missing note than from a solo or a bigger last chorus. Record the listener’s own words and the exact mix they heard. A second song that earns a preference with different instrumentation and a different voice would give us a reason to carry the method further.
