# SpoilerShield 프론트엔드

## 실행 방법

백엔드 서버를 먼저 실행합니다.

```powershell
cd backend
uvicorn main:app --reload
```

그다음 새 터미널에서 프론트엔드 폴더로 이동해 실행합니다.

```powershell
cd frontend
py -m http.server 5500
```

브라우저에서 `http://127.0.0.1:5500`에 접속합니다.

## 백엔드 API 연동

`script.js`의 `API_URL`은 다음 주소로 설정되어 있습니다.

```javascript
const API_URL = 'http://127.0.0.1:8000/api/check-spoiler';
```

프론트엔드 요청 형식:

```json
{
  "text": "사용자가 입력한 댓글"
}
```

기대하는 백엔드 응답 형식:

```json
{
  "sentences": [
    {
      "text": "문장 내용",
      "is_spoiler": false
    }
  ]
}
```

`is_spoiler`가 `true`인 문장만 가림 처리하고, 버튼을 누르면 해당 문장을 공개합니다.

> API Key는 프론트엔드에 저장하지 않습니다. 외부 AI 모델의 API Key는 백엔드 환경변수에서 관리합니다.

> `127.0.0.1`은 백엔드를 실행하는 본인 컴퓨터에서만 접근할 수 있는 주소입니다. 다른 팀원이 접속하려면 백엔드 서버를 배포하고 API_URL을 배포 주소로 변경해야 합니다.

샘플 댓글은 시연용으로 미리 작성된 데이터이며, 새 댓글의 분류 결과는 백엔드 API 응답을 사용합니다.
