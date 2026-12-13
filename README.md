# LG 에어컨 IR (Home Assistant 통합)

Controls an LG air conditioner as a real `climate` entity through a Zigbee2MQTT IR blaster (Tuya/Moes UFO-R11 style). Every command is computed from the full state, so no button learning is needed.

리모컨 버튼을 하나씩 학습하는 대신, LG 에어컨 신호 규칙으로 **설정 전체를 담은 신호를 계산해서** 보냅니다. HA에서 진짜 에어컨처럼 모드, 온도, 바람, 스윙을 조합해 쓸 수 있습니다.

## 기능

| 항목 | 값 |
|---|---|
| 운전 | 끄기, 냉방, 제습, 송풍, 자동 |
| 온도 | 18~30 °C, 1도 단위 |
| 바람 | 약, 중, 강, 자동 |
| 상하 스윙 / 좌우 스윙 | 고정, 스윙 |
| 프리셋 | 파워냉방 |
| 현재 온도 | 실내 온도 센서를 고르면 표시 |

- 꺼져 있을 때 바꾼 설정은 기억만 했다가 켤 때 함께 보냅니다.
- IR은 단방향이라 HA가 보여 주는 상태는 **마지막으로 보낸 설정**입니다. 실제 리모컨으로 조작하면 HA 상태와 어긋납니다.

## 확인한 리모컨

LG 휘센 리모컨 **AKB73455713**. 이 리모컨의 신호 13개를 학습해 계산 신호와 비트 단위로 같은지 확인했습니다 (`tests/`). 신호 구조는 [PROTOCOL.md](PROTOCOL.md)에 있습니다.
같은 LG 28비트 형식(헤더 8500/4250 µs)을 쓰는 다른 LG 리모컨에서도 동작할 가능성이 높지만 확인하지 않았습니다.

## 필요한 것

- Home Assistant 2026.12 이상, MQTT 통합
- Zigbee2MQTT에 붙은 Tuya 방식 IR 리모컨 (예: Moes UFO-R11). `zigbee2mqtt/<이름>/set`에 `{"ir_code_to_send": ...}`를 받는 장치

## 설치

**HACS:** 사용자 지정 저장소에 `https://github.com/dduneon/ha-lg-ir-ac`를 "Integration"으로 추가하고 설치한 뒤 재시작합니다.
**직접 설치:** `custom_components/lg_ir_ac` 폴더를 `/config/custom_components/`에 복사하고 재시작합니다.

설정 > 기기 및 서비스 > 통합 구성 요소 추가 > "LG 에어컨 (IR)"에서 IR 장치의 MQTT 토픽(기본 `zigbee2mqtt/ir_1/set`)과 실내 온도 센서(선택)를 고릅니다.

## 다른 리모컨 확인하기

`tools/`의 스크립트로 학습한 Tuya 코드를 풀어 볼 수 있습니다.

```bash
cd tools
python3 -c "from tuya import decode; from lg import parse, describe; v,c=parse(decode('<학습한 코드>')); print(v, describe(c))"
```

`lg` 변형이 나오고 `sum_ok=True`이면 이 통합과 같은 형식입니다.

## 테스트

```bash
pip install pytest-homeassistant-custom-component
pytest -o asyncio_mode=auto tests
```

## 출처

LG 28비트 형식, 체크섬, 스윙 명령 값은 [IRremoteESP8266](https://github.com/crankyoldgit/IRremoteESP8266)의 `ir_LG` 문서와 상수를 참고했고, 실제 리모컨 신호로 확인했습니다. 코드는 새로 작성했습니다.

LG전자와 관계없는 비공식 프로젝트입니다.
