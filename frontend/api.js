// Shared by every page: calls the API and turns its errors into a message.

async function callApi(path, options = {}) {
  let response;
  try {
    response = await fetch(API_BASE + path, options);
  } catch (error) {
    console.error(error);
    throw new Error("Can't reach the API. Is it running? Check the console.");
  }
  if (!response.ok) {
    throw new Error(await errorMessage(response));
  }
  if (response.status === 204) {
    return null;
  }
  return response.json();
}

async function errorMessage(response) {
  const status = `${response.status} ${response.statusText}`;
  const contentType = response.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    return status;
  }
  const body = await response.json();
  if (typeof body.detail === "string") {
    return `${status}: ${body.detail}`;
  }
  const problems = body.detail.map(
    (problem) => `${problem.loc[problem.loc.length - 1]}: ${problem.msg}`,
  );
  return `${status}: ${problems.join("; ")}`;
}