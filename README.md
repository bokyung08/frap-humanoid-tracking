<div align="center">

# FRAP

**Future Reference & Observation History for Humanoid Motion Tracking**

Unitree G1의 전신 동작 추종을 위한 미래 참조 이동 관측과 TCN 기반 제어 이력 인코딩

**Unitree G1 / PPO / TCN / Isaac Lab / PyTorch**

[Method](docs/METHOD.md) | [Evaluation](docs/EVALUATION.md) | [Code](g1_candidates/) | [Results](results/retained34_summary.csv) | [Demo Status](docs/DEMO_STATUS.md)

</div>

## At a Glance

참조 자세와 비슷한 몸을 만드는 것과 참조 경로를 따라 이동하는 것은 다른 문제이다. FRAP은 **앞으로 움직일 참조 몸통**과 **최근 로봇의 반응**을 한 PPO 정책에 연결하고, 위치 정확도와 동작 지속 성능을 따로 평가한다.

| Robot | Data | Training | Evaluation |
|:---:|:---:|:---:|:---:|
| Unitree G1, 29 joints | LAFAN1-G1, 고정 34클립 | 30,000 updates, 3 seeds | 클립당 16회, 첫 종료까지 |

## Results

![Baseline과 FRAP의 세 학습 시드 비교](assets/results.png)

| 지표 | Baseline | FRAP |
|:---|---:|---:|
| 세계좌표 몸통 위치 오차 (cm) | 66.54 ± 4.12 | **20.84 ± 0.61** |
| 골반 위치 제거 바디 오차 (mm) | 40.04 ± 1.15 | **24.24 ± 0.17** |
| 동작 완주율 (%) | 21.69 ± 2.61 | **25.43 ± 2.12** |

고정 34클립의 세 학습 시드 결과이다. ±는 시드 평균의 표본 표준편차이며 신뢰구간이 아니다. 클립별 평가 시행 평균, 클립 동일가중 평균, 시드 평균 순으로 집계하였다. 오차는 첫 종료 전 기록에서, 완주율은 참조 클립 끝 도달 여부로 계산하였다.

위치 오차는 줄었지만 연속 수행 성능의 개선 폭은 작았다. 개발 동작의 시뮬레이션 결과이며 실제 로봇이나 처음 보는 동작에 대한 일반화 성능을 주장하지 않는다. Baseline과 FRAP은 관측뿐 아니라 보상 및 종료 일정도 다르므로 단일 구성 요소의 효과로 해석하지 않는다.

## Method

![FRAP 정책 구조](assets/framework.png)

| 구성 | 내용 |
|:---|:---|
| Future anchor | 현재 참조 좌표계에서 최대 100 ms 뒤의 이동 3차원과 회전 6차원 |
| Future joints | 같은 참조 모션의 미래 관절각과 속도 58차원 |
| Observation history | 최근 200 ms, 10개 제어 시점의 피드백을 TCN으로 인코딩 |
| PPO policy | 현재 관측과 이력 임베딩을 결합하여 29개 관절의 목표 잔차 출력 |
| Reward | 전역 앵커 폭 고정, 바디 관련 폭 적응 및 종료 일정 |

실제 미래 로봇 상태가 아니라 미리 제공된 참조 모션의 미래를 읽는다. REF와 CV는 앵커 정보원 비교 조건이며 둘을 동시에 입력하는 구조가 아니다.

## Engineering

- 미래 앵커 관측과 TCN 이력 분기를 기존 PPO 경로에 연결
- 새 난수 표본을 추가하지 않는 관측 이력 캐시와 초기화 경계 처리
- 독립 학습 시드와 평가 시행의 구분, 좌표계별 오차 및 동작 완주율 분석
- 기록된 자세와 원래 G1 형상을 이용한 시각화, 원자료 및 산출물 해시 검사

## Code Map

| 파일 | 역할 |
|:---|:---|
| [`p6_anchor_preview.py`](g1_candidates/p6_anchor_preview.py) | 실제 미래 참조와 CV 외삽의 앵커 이동 관측 |
| [`p5_preview.py`](g1_candidates/p5_preview.py) | 미래 관절 상태 관측 |
| [`ref_history.py`](g1_candidates/ref_history.py) | 제어 시점별 피드백 캐시와 이력 입력 구성 |
| [`ref_history_policy.py`](g1_candidates/ref_history_policy.py) | TCN 및 MLP 이력 인코더와 정책 연결 |
| [`p2_anchor.py`](g1_candidates/p2_anchor.py) | 앵커 보상 구성 |
| [`plot_results.py`](tools/plot_results.py) | 공개 집계 CSV로 결과 그림 재생성 |

이 저장소는 연구 확장 모듈과 집계 결과를 공개한 포트폴리오이다. 전체 학습 환경, 모델, 데이터와 비공개 실험 관리 파일은 포함하지 않는다. 학습 모듈은 당시 PyTorch 2.5.1, Isaac Lab 2.1 및 RSL-RL 환경과 별도의 BeyondMimic 태스크를 전제로 한다. 이 저장소만으로 학습과 평가를 재현할 수 있다고 주장하지 않는다.

## Reproduce the Figure

```bash
python -m pip install -r requirements-figures.txt
python tools/plot_results.py --out assets/results_regenerated.png
python -m unittest discover -s tests -v
```

그림은 저장된 집계표를 다시 그리며 학습이나 시뮬레이션을 실행하지 않는다. 기존 파일을 덮어쓰지 않는다.

## Demonstrations and Release Scope

춤, 격투, 점프, 달리기, 전력질주, 걷기의 비교 영상과 로컬 HTML 갤러리는 별도의 비공개 연구 보관본에 있다. 영상의 공개 배포 범위를 확인하기 전까지 이 저장소에는 넣지 않는다. 데이터 이용 조건과 분리 원칙은 [Demo Status](docs/DEMO_STATUS.md)에 기록한다.

학번, 연락처, 과목 문서, 내부 경로, 과거 연구 커밋과 원본 자세 배열은 공개하지 않는다. 공개 파일의 SHA256과 원수치 대응 관계는 [publication.json](publication.json)에 기록한다.

## Acknowledgements

BeyondMimic, Isaac Lab, RSL-RL과 LAFAN1 연구를 바탕으로 진행하였다. 외부 구현과 데이터의 출처는 [THIRD_PARTY.md](THIRD_PARTY.md)에 기록한다. 실제 로봇 검증이나 선행연구 대비 최고 성능을 주장하지 않는다.
