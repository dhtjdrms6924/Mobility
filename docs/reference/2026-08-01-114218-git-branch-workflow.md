# Mobility Git 브랜치 작업 가이드

> 작성 시각: 2026-08-01-114218

## 1. 현재 저장소 구성

이 저장소에는 두 개의 remote가 있다.

| 이름 | 저장소 | 권장 역할 |
|---|---|---|
| `origin` | `ukh0415/mobility_ws` | 개인 fork, 작업 브랜치를 push하는 곳 |
| `upstream` | `dhtjdrms6924/Mobility` | 원본 저장소, 최신 `main`을 가져오고 PR을 보내는 곳 |

주요 브랜치는 다음 역할로 사용한다.

| 브랜치 | 역할 |
|---|---|
| 로컬 `main` | `upstream/main`을 따라가는 기준 브랜치 |
| 로컬 `ukh0415` | 실제 수정과 commit을 수행하는 작업 브랜치 |
| `origin/ukh0415` | 개인 작업 브랜치의 원격 사본 및 PR 출발점 |
| `upstream/main` | 최종 결과가 합쳐지는 원본 기준 브랜치 |
| `upstream/ukh0415` | 원본 저장소에 만들어진 작업 브랜치. 권한과 협업 정책에 따라 사용 |

`main`에서는 직접 작업하지 않고, `ukh0415` 또는 작업별 feature 브랜치에서
수정하는 것을 권장한다.

## 2. 명령 표기 이해하기

```text
main                 로컬 브랜치
ukh0415              로컬 브랜치
origin/main          origin에서 마지막으로 확인한 main 상태
origin/ukh0415       origin에서 마지막으로 확인한 ukh0415 상태
upstream/main        upstream에서 마지막으로 확인한 main 상태
upstream/ukh0415     upstream에서 마지막으로 확인한 ukh0415 상태
```

`origin/main`과 `upstream/main`은 직접 작업하는 로컬 브랜치가 아니라, 마지막
`fetch` 시점의 원격 상태를 나타내는 remote-tracking branch다.

## 3. 권장 작업 순서

### 3.1 작업 시작 전 main 갱신

저장소 루트에서 실행한다.

```bash
cd /home/ukh0415/Mobility/mobility_ws
git status
git fetch upstream
git switch main
git merge --ff-only upstream/main
```

- `git fetch upstream`: upstream의 최신 정보를 가져오지만 작업 파일은 바꾸지 않는다.
- `git switch main`: 로컬 main으로 이동한다.
- `git merge --ff-only upstream/main`: 로컬 main을 upstream/main과 동일한 최신
  위치까지 fast-forward한다. 로컬 main에 별도 commit이 있으면 자동 merge
  commit을 만들지 않고 중단한다.

작업 파일이 수정된 상태에서는 브랜치 전환 전에 commit하거나 임시 보관 여부를
먼저 판단한다.

### 3.2 작업 브랜치를 최신 main 위로 갱신

```bash
git switch ukh0415
git rebase main
```

`rebase`는 로컬 `ukh0415`의 commit을 최신 main 뒤로 다시 배치한다. 아직 다른
사람과 공유하지 않은 개인 commit에 사용하는 것이 적합하다.

충돌이 발생하면 파일을 수정한 뒤 다음과 같이 계속한다.

```bash
git add <충돌을 해결한 파일>
git rebase --continue
```

rebase를 취소하고 이전 상태로 돌아가려면 다음 명령을 사용한다.

```bash
git rebase --abort
```

### 3.3 코드 수정 및 확인

```bash
git status
git diff
```

변경한 파일만 선택해서 stage한다.

```bash
git add <파일1> <파일2>
git diff --cached
```

모든 파일을 무조건 `git add .`로 올리기 전에 빌드 산출물이나 의도하지 않은
변경이 포함되지 않았는지 확인한다.

### 3.4 commit

```bash
git commit -m "변경 내용을 설명하는 메시지"
```

commit 후 상태와 이력을 확인한다.

```bash
git status
git log --oneline --decorate -5
```

### 3.5 개인 fork에 push

가장 일반적이고 안전한 방식은 작업 브랜치를 `origin`에 push하는 것이다.

최초 한 번:

```bash
git push -u origin ukh0415
```

이후:

```bash
git push
```

그다음 GitHub에서 다음 방향으로 Pull Request를 생성한다.

```text
base repository: dhtjdrms6924/Mobility
base branch:     main
head repository: ukh0415/mobility_ws
compare branch:  ukh0415
```

### 3.6 upstream의 작업 브랜치를 사용하는 경우

원본 저장소에 `upstream/ukh0415` 브랜치를 사용할 권한이 있고 팀에서 그 방식을
사용하기로 했다면 다음처럼 push할 수 있다.

```bash
git push -u upstream ukh0415
```

그다음 `upstream/ukh0415`에서 `upstream/main`으로 PR을 생성한다. `origin` 방식과
`upstream/ukh0415` 방식을 동시에 섞기보다는 팀에서 한 가지를 정해 사용하는 것이
좋다.

## 4. upstream/main에 직접 push하는 경우

PR 없이 main에 직접 반영할 권한과 합의가 있을 때만 사용한다.

```bash
git fetch upstream
git rebase upstream/main
git push upstream HEAD:main
```

`HEAD:main`은 현재 체크아웃한 commit을 upstream의 main으로 보내라는 refspec이다.

다음 명령은 올바르지 않다.

```bash
git push upstream/main
```

Git은 `upstream/main` 전체를 remote 이름으로 해석하므로 실패한다.

다음 명령도 현재 작업 브랜치를 push한다는 의미가 아니다.

```bash
git push upstream main
```

이 명령은 로컬 `main`을 upstream의 `main`으로 push한다. 현재 `ukh0415`의 변경을
직접 main에 보낼 때는 `git push upstream HEAD:main`을 사용한다.

## 5. PR이 main에 합쳐진 후

먼저 로컬 main을 다시 갱신한다.

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
```

같은 `ukh0415` 브랜치를 계속 사용한다면 최신 main을 반영한다.

```bash
git switch ukh0415
git rebase main
```

이미 push한 브랜치를 rebase하면 commit ID가 변경될 수 있다. 이때 원격 브랜치를
갱신해야 한다면 다른 사람이 그 브랜치를 사용하지 않는지 확인한 뒤에만 다음을
사용한다.

```bash
git push --force-with-lease origin ukh0415
```

`--force-with-lease`도 원격 이력을 바꾸므로 공동 작업 브랜치에는 사용하지 않는다.
장기적으로는 `ukh0415` 하나를 계속 재사용하기보다 다음처럼 작업별 브랜치를 새로
만드는 것이 더 명확하다.

```bash
git switch main
git switch -c feature/<작업명>
```

## 6. pull은 언제 사용하는가

`git pull`은 내부적으로 fetch 후 merge 또는 rebase까지 한 번에 수행한다. 편리하지만
어떤 기준으로 이력이 합쳐졌는지 놓치기 쉬우므로 이 프로젝트에서는 다음과 같이
단계를 나누는 것을 권장한다.

```bash
git fetch upstream
git switch main
git merge --ff-only upstream/main
```

개인 작업 브랜치에 등록된 원격 변경을 그대로 받을 때만 다음처럼 명시적으로
사용할 수 있다.

```bash
git switch ukh0415
git pull --rebase origin ukh0415
```

단, `origin/ukh0415`와 `upstream/ukh0415` 중 어느 브랜치를 기준으로 사용하는지
먼저 정해야 한다. 두 원격의 같은 이름 브랜치를 번갈아 pull하면 이력 관리가
혼란스러워진다.

## 7. 일상 작업 요약

권장하는 fork 및 PR 흐름은 다음과 같다.

```bash
cd /home/ukh0415/Mobility/mobility_ws

git fetch upstream
git switch main
git merge --ff-only upstream/main

git switch ukh0415
git rebase main

# 파일 수정 및 테스트
git status
git diff
git add <변경 파일>
git diff --cached
git commit -m "작업 내용"

git push -u origin ukh0415  # 최초 한 번
# 이후에는 git push
```

마지막으로 GitHub에서 `origin/ukh0415`에서 `upstream/main` 방향으로 PR을 생성한다.

