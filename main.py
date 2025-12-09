import asyncio
import json
import re
from concurrent.futures import ProcessPoolExecutor

import aiohttp
import uvloop
from aiohttp import request
from aiomultiprocess import Pool
from bs4 import BeautifulSoup


async def get(url, session, tries=0):
    try:
        async with session.get(url, ssl=False) as response:
            functionName = str(url)[83:-5]
            if response.ok:
                text = await response.text("utf-8")
                soup = BeautifulSoup(text, "html.parser")
                return {
                    "responseOK": 1,
                    "url": url,
                    "function": functionName,
                    "page": soup,
                    # "page": soup.get_text(),
                }
            else:
                return {
                    "responseOK": -1,
                    "url": url,
                    "function": functionName,
                    "tries": tries + 1,
                }
    except Exception as e:
        functionName = str(url)[83:-5]
        return {
            "responseOK": -1,
            "url": url,
            "function": functionName,
            "tries": tries + 1,
        }


async def createJsonNode(result):
    # print(result["page"])
    # Get function name
    functionName = ""
    for pFunctionName in result["page"].find_all("p", class_="pFunctionName"):
        if pFunctionName.get_text().strip() != result["function"].strip():
            print(
                f"WARNING: Function names don't match for {pFunctionName.get_text()} and {result['function']}"
            )
            result["function"] = pFunctionName.get_text().strip()
        functionName = pFunctionName.get_text().strip()

    # get description
    description: str = ""

    for pBody in result["page"].find_all("p", class_="pBody"):
        # print(pBody.find_next_sibling("p").getText())
        if pBody.find_next_sibling("p")["class"] == ["SubHeading"]:
            description += f"{pBody.get_text()}"
            break
        else:
            description += f"{pBody.get_text()}\n"
    description.strip()
    # Syntax Example
    syntaxExample: str = ""
    for syntax in result["page"].find_all("p", class_="SubHeading", string="Syntax"):
        if syntax.find_next_sibling("p")["class"] == ["pBody"]:
            syntaxExample = f"{syntax.find_next_sibling('p').get_text()}"
            break
        else:
            syntaxExample = ""

    # TODO: This is borked, dont base it off of bold/em, base it off of second line from syntax to return val
    # parameters
    params = []
    for paraBody in result["page"].find_all("p", class_="pBody"):
        # print(pBody.find_next_sibling("p").getText())
        paraEm = paraBody.find(class_="cEmphasis")
        paraBold = paraBody.find(class_="cBold")  # Dont pick up on syntax example
        if paraEm is not None and paraBold is None:
            params.append(
                (
                    paraBody.get_text().strip().replace("\\n", "").replace("\\r", ""),
                    paraBody.find_next_sibling(class_="pSyntaxBodyNewPara")
                    .get_text()
                    .strip()
                    .replace("\n", "")
                    .replace("\r", ""),
                )
            )

    # return value description
    returnDescriptionStr: str = ""

    for returnDescription in result["page"].find_all(
        "p", class_="SubHeading", string=re.compile("Return.Value")
    ):
        if returnDescription.find_next_sibling("p")["class"] == ["pBody"]:
            returnDescriptionStr += (
                f"{returnDescription.find_next_sibling('p').get_text()}"
            )
            break
        else:
            returnDescriptionStr = "N/A or missing"
            print(f"Error getting return value description for {result['function']}")

    exampleCode: str = ""
    for example in result["page"].find_all("div", id="syntax"):
        if functionName in example.get_text():
            for line in example.contents[0]:
                if line.get_text().strip() != "":
                    print(f"{line.get_text()}")
                    exampleCode += f"{line.get_text()}\n"
    if exampleCode == "":
        exampleCode = "No example found"
    else:
        exampleCode.strip()
    url = result["url"]
    outputNodeDict: dict = {
        functionName.lower(): {
            "name": functionName,
            "returnType": returnDescriptionStr,
            "syntax": syntaxExample,
            "params": params,
            "doc": description,
            "url": url,
            "example": f"""{exampleCode}""",
        }
    }
    outputNodeJson = json.dumps(outputNodeDict)
    print(outputNodeJson)


#     print(f"""
# function name: {functionName}
# returnDescription: {returnDescriptionStr}
# syntax example: {syntaxExample}
# params: {params}
# docstring: {description}
# url: {url}
# example: {exampleCode}
#         """)


async def main(num_procs: int):
    # jsonFile = open("urls.jsonl")
    jsonFile = open("test.json")
    jsonurlsin = json.load(jsonFile)

    urls = [item["url"] for item in jsonurlsin.values()]
    returnVal = []

    async with aiohttp.ClientSession() as session:
        tasks = [asyncio.create_task(get(url, session)) for url in urls]

        for task in asyncio.as_completed(tasks):
            result = await task
            if result["responseOK"] == -1:
                if result["tries"] < 5:
                    tasks.append(
                        asyncio.create_task(
                            get(result["url"], session, result["tries"])
                        )
                    )
                else:
                    # print(f"""{result["function"]} failed""")
                    returnVal.append(result)

                    # returnVal.append(f"""{result["function"]} failed""")

            else:
                returnVal.append(result)

        val = returnVal[0]
        await createJsonNode(val)


if __name__ == "__main__":
    asyncio.run(main(200))
