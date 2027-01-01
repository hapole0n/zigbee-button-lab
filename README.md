English | [Polski](README.pl.md)

# zigbee-button-lab

![A flat at night from above. A letter flies from the button over the hall lamp to the bridge and back, the lamp by the bed turns blue. Then the hall lamp loses its power, the next letters are lost, and a new way over two other lamps is found. In the corner a photo of the blue lamp from class](docs/assets/banner.webp)

**In class our button switched a lamp and a relay through a bridge, and we recorded no radio frame. So the network and the frames on this page are a simulation. They follow the public standards (IEEE 802.15.4 and Zigbee) from knowledge, not from a recording, and were not compared with a real network.**

![The network heals: two presses without light, on the third one the button finds a new neighbour, and the lamp by the bed turns blue after 855 ms](docs/assets/heal.webp)

[![CI](https://github.com/hapole0n/zigbee-button-lab/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/zigbee-button-lab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

A smart lamp also passes on the messages of its neighbours. Somebody switches it off at the wall, and the button in the next room stops working. This repository shows why, how long the network needs to heal and what helps.

In 938 random brick flats of the simulation the lamp next to the button lost its power. **A button that looks for a new neighbour at once gives light after 0.72 s. One that looks only after the third failure needs three presses, that is 4.7 s when somebody presses every 2 seconds (assumed). One that never looks never works again, although every one of these flats had another way.** A button paired at a smart socket, which passes messages on like a lamp, did not notice anything.

How a button behaves after a lost message is an assumption, so several kinds are compared.

![Photo of the stand: a lamp that shines blue, a telephone, a white bridge, a relay and the panel with six small lights](docs/assets/stand.jpg)

This is the real part: laboratory 5 of building management systems, 14 December 2026. One click made the lamp blue, a double click warm white, a long press switched it off.

## Why the button stops

The button has a small battery, so it sleeps. A press wakes it, it talks to exactly one neighbour, its parent, and sleeps again. The lamps have power from the wall. They are awake all the time and pass messages on.

1. The parent has to confirm every message (ACK), within a millisecond. A lamp without power confirms nothing.
2. The button repeats its message three times and gives up, in the film after 28 ms. Nobody is told that the lamp is gone.
3. The other lamps find new ways without help. The button needs a new parent, and its maker decides when it starts to look for one.

The third press of the film, piece by piece:

| Time | What happens |
|---|---|
| 0 to 34 ms | four calls to the dark hall lamp |
| 34 to 172 ms | the button listens, three neighbours answer |
| 172 to 675 ms | it joins the bedroom lamp (rejoin), 492 ms of this is a fixed waiting time |
| 680 to 702 ms | the bedroom lamp still knows the old way and calls the hall lamp four times too |
| 702 to 799 ms | it asks everybody for a way (route request), the answer comes through the kitchen |
| 799 to 855 ms | message to the bridge, 40 ms for its decision (assumed), command to the lamp |

After that a click needs 65 ms again. The furniture of the film is random draw number 4, chosen because its new way is long enough to see. In 266 of 400 draws the bedroom lamp reached the bridge directly, in 129 through the kitchen, and in 5 the first press found no way.

```mermaid
flowchart LR
    B[button, asleep] -- "4 tries" --> H[hall lamp, no power]
    B -. "new parent" .-> L[bedroom lamp]
    L -. "new way" .-> K[kitchen lamp]
    K --> G[bridge]
    G --> K --> L
```

## What helps

![The same simulated flat three times, in real time. The first button never works again, the second one works from the third press, the third one, paired at a smart socket, works at once](docs/assets/help.webp)

This film runs in real time. The table shows medians over the same random flats, with one press every 2 seconds (assumed). "Never again" means no light within ten presses.

| Button | First press | Light after | Never again, brick | Never again, concrete |
|---|---|---|---|---|
| looks at once | works, but late | 0.72 s | 0 of 938 | 12 of 945 |
| looks after three presses | nothing | 4.7 s | 0 of 938 | 12 of 945 |
| never looks | nothing | never | 938 of 938 | 945 of 945 |
| never looks, but paired at a smart socket | works | 0.06 s | 0 of 938 | 6 of 950 |

- **Leave the lamp its power.** Put the button over the wall switch, or cover the switch.
- **Pair the button next to something that always has power:** a smart socket or the bridge. The dark lamp is then not its parent, and the others find a new way by themselves.
- **Do not build a network of two lamps.** In concrete flats with two smart lamps 19.4 % of the buttons never worked again, with four 4.0 %, with six 0.8 %. These buttons look after three presses.

![Share of buttons that never work again, for two to six smart lamps: from 19 to 1 percent in a concrete flat and from 22 to 2 percent in a brick house. With one more smart socket it is lower everywhere](docs/assets/lamps.png)

The bars in the chart cover only the random choice of the flats. The assumed values matter more: with a wall of 12 or 18 dB instead of 15 dB the 19.4 % become 13.3 or 25.7 %, with more noise (-90 instead of -96 dBm) 25.8 %.

When another lamp loses its power, one that is not the parent, the button hardly notices: in brick flats 917 of 917 buttons worked at once (light in less than half a second), in concrete flats 910 of 926. The trouble comes from the lost parent. The ways between the lamps repair themselves.

The button can also believe that all is well when it is not. Its neighbour confirms every message, even if that neighbour has no way to the bridge. In concrete flats with three lamps this was the reason for 13 of the 75 buttons that never worked again, although good links were there. A button that waits for an answer from the bridge had no such case.

## One click, byte by byte

![The 48 bytes of one click, the layers light up one after another, then the encrypted part is opened with the key](docs/assets/frame.webp)

One click is 48 bytes long and 1.7 ms on the air. Three bytes say what to do. The other 45 are for the way and for security: 11 for one hop, 8 for the whole way, 18 for counter, address and signature, 8 for the part of the device.

```
$ beelab frame toggle
61 88 2F 62 1A 07 3C 21 5B 48 02 00 00 21 5B 1E 90 28 01 00 00 00 01 00 ...
MAC    5 07 3C                    next hop       0x3C07               who has to receive this frame now
NWK   11 00 00                    to             0x0000               the bridge, always 0x0000
ZCL   41 47                       command        0x02                 toggle
```

The builder and the parser know on, off, toggle, brightness, colour and warmth of the light, with and without encryption. The tests compare the checksum with the example frame in IEEE 802.15.4, the cipher with a published test vector (AES-CCM*) and whole encrypted frames with a second implementation. Addresses and keys are invented.

The checksum sees every damage of up to three bits, that is calculated for all combinations. Of the 891,881,376 ways to damage four bits it misses 25,248. The signature (MIC, 4 bytes) is there for those, and for people: a test flips one bit in every encrypted or signed byte, repairs the checksum, and the parser refuses every such frame.

## The price of a double click

![Wrong answers against the waiting time of the button: with 350 ms both kinds of mistakes are below 2 percent](docs/assets/button.png)

A button cannot know that a click is over. It has to wait whether a second one comes. With 350 ms it takes 1.6 % of the double clicks for two clicks and 1.8 % of two separate clicks for a double click. The price: a single click comes 460 ms (median) after the finger went down. The way through the radio needs only 56 ms in the median flat, 40 of them assumed for the bridge. The timing of the fingers is assumed as well, nobody was measured.

## The scenes from class

![The blue lamp and three screens of the telephone: a click switches channel 1 on, a double click switches everything on and then off, a click switches channel 1 off after one minute](docs/assets/screens.jpg)

The scenes of the laboratory are in [data/lab5.yaml](data/lab5.yaml), copied from our screens and the report. `beelab scenes` runs them with a clock that does not wait.

![Time line of three scenes: off after 1, 2 and 3 minutes, in class more than 30 seconds later](docs/assets/scenes.png)

`beelab scenes` presses after 0, 2 and 10 s, like the three test presses in the history of our button. In the chart every bar begins with its own press. In class the three delayed scenes of the button came more than 30 s late. The two that were started in the telephone came after about one minute, as set. From a press of the button to the click of the relay it took about 3 to 10 s. These are estimates of the group. The radio hops of the simulation explain less than a tenth of a second. We did not measure where the rest comes from: the bridge, the telephone application, its server or the Wi-Fi of the laboratory.

## What went wrong and what I changed

| What | How it came out | Now |
|---|---|---|
| Our scene for a double click had two orders, first all on, then all off | In class both channels were always off at the end, it never toggled | A test runs it from all four starting states and shows why |
| Nobody used a stopwatch and nobody recorded the radio in class | The times are estimates, and it is not known which part was slow | The simulation keeps finger, radio and bridge apart. Next time: a stopwatch and a USB stick that records frames |
| The first parser did not look at the control byte of the security header | A test with one flipped bit in every signed byte got a forged frame through | The byte is checked, all such frames are refused |
| The builder and the parser share the rule for the encryption | With a wrong one-time value (nonce) put in on purpose all tests still passed | Two whole encrypted frames from a second implementation are compared byte by byte |
| The first button believed the confirmation of its neighbour | It stayed with a lamp that had no way to the bridge | A second kind of button waits for an answer from the bridge, both are in the chart |

## Run it

```bash
git clone https://github.com/hapole0n/zigbee-button-lab
cd zigbee-button-lab
python -m venv .venv && source .venv/bin/activate
pip install -e ".[pictures,dev]"
beelab heal --events                                 # the flat of the film, every message with its time
beelab heal --lost-after 1 --wall brick              # another button, other walls
beelab heal --no-kitchen                             # without the kitchen lamp there is no way back
beelab study --flats 200 --wall concrete             # statistics over random flats
beelab frame colour 11469 5243 5                     # build a frame and take it apart
beelab explain 61882F621A073C215B48000000215B1E90000106000401011101050179E4   # take bytes apart
beelab button                                        # waiting time against wrong answers
beelab scenes --late 30                              # the scenes from class
pytest
```

On Windows activate with `.venv\Scripts\activate`. `python tools/results.py` writes every calculated number of this page to [results.json](results.json), `tools/charts.py` and `tools/films.py` draw the pictures (the films need ffmpeg and img2webp). Films in full size are in the [release](https://github.com/hapole0n/zigbee-button-lab/releases/latest).

| Folder | What |
|---|---|
| `src/beelab/` | frames, flat and radio, network, statistics, button, scenes, command line |
| `data/` | the scenes from class |
| `tools/` | numbers, charts, photo, ray tracer and films |
| `tests/` | 193 tests: published values, whole frames from a second implementation, cases counted on paper, damaged and forged frames, dead lamps, the numbers of this page |
| `coursework/` | parts of our report and five of its screens |

## Limitations

- No real network was measured. These values are assumed: the loss of a wall (3, 8 and 15 dB), the noise (-96 dBm), the furniture (spread 4 dB), the sending power (4 dBm), the antennas (-8 dB), the loss with distance (exponent 2.2), the wait that grows with every repeat, the patience of the devices (1 and 1.6 s), 5 ms until the button is awake, 40 ms for the bridge, 2 s between two presses and the timing of the fingers. They are in [flat.py](src/beelab/flat.py), [network.py](src/beelab/network.py), [study.py](src/beelab/study.py) and [button.py](src/beelab/button.py), change them there.
- Real buttons differ. What the button from class does after a lost message is not known, we did not try it.
- Doors count as walls, all rooms are on one floor, and two devices never speak at the same moment. A busy network with much Wi-Fi around is worse than this one.
- The parser understands one kind of data frame. It does not record anything and does not talk to hardware.
- Without walls the simulated signal falls to the assumed noise only at 226 m, and 93 % of the frames still arrive there. That is optimistic for small devices, so real ways can break earlier.
- The flats are random rectangles with 4 to 13 rooms, no survey of real homes. They have on average 7 rooms and 5 smart lamps.

Ideas for later: record real frames with a USB stick and feed them to the parser, measure a real button with a lamp that is switched off, several floors, a page where you place the lamps with the mouse.

## About

Laboratory 5 of Systemy zarządzania budynkiem (building management systems), master's degree at Lublin University of Technology, 14 December 2026. The scenes and the report are work of our group: Oleh Kropyva, Illia Lipsha, Ihor Paukov and Fedorchuk. The simulation is from December 2026. See also [iot-home-lab](https://github.com/hapole0n/iot-home-lab) (laboratory 3) and [radio-433-lab](https://github.com/hapole0n/radio-433-lab) (laboratory 4).

The files in `coursework/` were put into git in December 2026, each commit carries the date of its file. Everything else carries the day on which it was written. Parts of the report that show the name of our lamp or the instruction are left out.

Code: [MIT](LICENSE), without the texts and pictures of the group (`coursework/`, `docs/photos/`, `stand.jpg`, `screens.jpg`). Fonts in `tools/style/fonts`: SIL Open Font License. Zigbee is a mark of the Connectivity Standards Alliance, this project has no connection with it. Contact: mail@kropyva.com
